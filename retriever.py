"""
Retriever — Configurable search pipeline with hybrid fusion + cross-encoder re-ranking.

Pipeline (configurable via SEARCH_STRATEGY):
  vector_only : Vector search only
  bm25_only   : BM25 keyword search only
  hybrid      : Vector + BM25 → Fusion (RRF or Weighted) → optional Cross-Encoder re-rank

Fusion methods (configurable via FUSION_METHOD):
  rrf      : Reciprocal Rank Fusion — rank-based, parameter-free (default)
  weighted : Weighted Score Fusion — alpha-blended normalized scores

All settings can be changed at runtime via update_search_config() / REST API,
without restart. Defaults are loaded from config.py.

The BM25 index is built lazily from ChromaDB collection data and cached at module level.
Cache is invalidated automatically when collection.count() changes.
"""

import logging
import time
from dataclasses import dataclass

from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

from config import (
    EMBEDDING_MODEL,
    FUSION_METHOD,
    HYBRID_ALPHA,
    RERANK_CANDIDATE_MULTIPLIER,
    RERANK_ENABLED,
    RERANK_MODEL,
    RRF_K,
    SEARCH_CANDIDATE_MULTIPLIER,
    SEARCH_STRATEGY,
    TOP_K,
)
from indexer import get_chroma_collection

logger = logging.getLogger(__name__)


# ──────────────────────────────────────
# Runtime config (mutable, reset on restart)
# ──────────────────────────────────────

_runtime_config: dict = {
    "search_strategy": SEARCH_STRATEGY,
    "hybrid_alpha": HYBRID_ALPHA,
    "fusion_method": FUSION_METHOD,
    "rerank_enabled": RERANK_ENABLED,
}

VALID_STRATEGIES = {"vector_only", "bm25_only", "hybrid"}
VALID_FUSION_METHODS = {"rrf", "weighted"}


def get_search_config() -> dict:
    """Return current runtime search config."""
    return dict(_runtime_config)


def update_search_config(
    *,
    strategy: str | None = None,
    alpha: float | None = None,
    rerank_enabled: bool | None = None,
    fusion_method: str | None = None,
) -> dict:
    """Update runtime search config. Returns the updated config.

    Raises ValueError on invalid values.
    """
    if strategy is not None:
        if strategy not in VALID_STRATEGIES:
            raise ValueError(f"strategy must be one of {VALID_STRATEGIES}, got {strategy!r}")
        _runtime_config["search_strategy"] = strategy

    if alpha is not None:
        if not 0.0 <= alpha <= 1.0:
            raise ValueError(f"alpha must be 0.0-1.0, got {alpha}")
        _runtime_config["hybrid_alpha"] = alpha

    if fusion_method is not None:
        if fusion_method not in VALID_FUSION_METHODS:
            raise ValueError(f"fusion_method must be one of {VALID_FUSION_METHODS}, got {fusion_method!r}")
        _runtime_config["fusion_method"] = fusion_method

    if rerank_enabled is not None:
        _runtime_config["rerank_enabled"] = bool(rerank_enabled)

    logger.info("Search config updated: %s", _runtime_config)
    return dict(_runtime_config)


@dataclass
class RetrievedChunk:
    """A retrieved chunk with metadata."""
    text: str
    source_file: str
    source_dir: str
    chunk_index: int
    distance: float  # cosine distance (smaller = more similar)

    @property
    def similarity(self) -> float:
        """Cosine similarity = 1 - distance."""
        return 1.0 - self.distance


# ──────────────────────────────────────
# Cache: Embedding model
# ──────────────────────────────────────

_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    """Load and cache the embedding model."""
    global _model
    if _model is None:
        logger.info("Loading embedding model: %s", EMBEDDING_MODEL)
        _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model


# ──────────────────────────────────────
# Cache: Cross-encoder model
# ──────────────────────────────────────

_cross_encoder: CrossEncoder | None = None


def _get_cross_encoder() -> CrossEncoder:
    """Load and cache the cross-encoder reranking model."""
    global _cross_encoder
    if _cross_encoder is None:
        logger.info("Loading cross-encoder model: %s", RERANK_MODEL)
        _cross_encoder = CrossEncoder(RERANK_MODEL)
    return _cross_encoder


# ──────────────────────────────────────
# Cache: BM25 index
# ──────────────────────────────────────

_bm25_index: BM25Okapi | None = None
_bm25_corpus_meta: list[dict] | None = None  # metadata per document, aligned with BM25 corpus
_bm25_corpus_docs: list[str] | None = None   # raw text per document, aligned with BM25 corpus
_bm25_doc_count: int = 0                     # collection.count() at build time


def _tokenize(text: str) -> list[str]:
    """Simple whitespace tokenizer with lowercasing.

    Sufficient for BM25 keyword matching — no NLP pipeline needed.
    """
    return text.lower().split()


def _build_bm25_index() -> None:
    """Build (or rebuild) the BM25 index from all documents in ChromaDB.

    Fetches every document + metadata from the collection, tokenizes them,
    and creates a BM25Okapi index. Results are cached at module level.
    """
    global _bm25_index, _bm25_corpus_meta, _bm25_corpus_docs, _bm25_doc_count

    collection = get_chroma_collection()
    count = collection.count()

    if count == 0:
        _bm25_index = None
        _bm25_corpus_meta = []
        _bm25_corpus_docs = []
        _bm25_doc_count = 0
        logger.info("BM25 index: collection empty, nothing to index")
        return

    # Fetch all documents and metadata from ChromaDB
    all_data = collection.get(include=["documents", "metadatas"])
    documents: list[str] = all_data["documents"]
    metadatas: list[dict] = all_data["metadatas"]

    # Tokenize corpus for BM25
    tokenized_corpus = [_tokenize(doc) for doc in documents]

    _bm25_index = BM25Okapi(tokenized_corpus)
    _bm25_corpus_meta = metadatas
    _bm25_corpus_docs = documents
    _bm25_doc_count = count

    logger.info("BM25 index built: %d documents", count)


def _get_bm25_index() -> tuple[BM25Okapi | None, list[str], list[dict]]:
    """Get the cached BM25 index, rebuilding if collection changed.

    Returns:
        Tuple of (bm25_index, corpus_docs, corpus_meta).
        bm25_index is None if collection is empty.
    """
    collection = get_chroma_collection()
    current_count = collection.count()

    if _bm25_index is None or current_count != _bm25_doc_count:
        logger.info("BM25 cache miss (count: %d -> %d), rebuilding", _bm25_doc_count, current_count)
        _build_bm25_index()

    return _bm25_index, _bm25_corpus_docs or [], _bm25_corpus_meta or []


# ──────────────────────────────────────
# Search: BM25 keyword search
# ──────────────────────────────────────

def _bm25_search(query: str, top_k: int = TOP_K) -> list[RetrievedChunk]:
    """Search using BM25 keyword matching.

    Tokenizes the query, scores all documents, and returns top-k results.
    BM25 scores are normalized to a 0-1 range and converted to a distance
    (distance = 1 - normalized_score) for consistency with vector search.

    Args:
        query: user's question
        top_k: number of chunks to return

    Returns:
        List of RetrievedChunk sorted by BM25 relevance descending.
        Empty list if collection is empty or no matches found.
    """
    bm25, docs, metas = _get_bm25_index()

    if bm25 is None or not docs:
        return []

    tokenized_query = _tokenize(query)
    scores = bm25.get_scores(tokenized_query)

    # Get top-k indices by score (descending)
    top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]

    # Normalize scores to 0-1 range
    max_score = max(scores) if max(scores) > 0 else 1.0

    chunks: list[RetrievedChunk] = []
    for idx in top_indices:
        score = scores[idx]
        if score <= 0:
            break  # no point returning zero-score results

        normalized_score = score / max_score  # 0-1, higher = more relevant
        distance = 1.0 - normalized_score     # convert to distance for consistency

        meta = metas[idx]
        chunk = RetrievedChunk(
            text=docs[idx],
            source_file=meta["source_file"],
            source_dir=meta["source_dir"],
            chunk_index=meta["chunk_index"],
            distance=distance,
        )
        chunks.append(chunk)

    logger.debug("BM25 search: query=%r, results=%d", query, len(chunks))
    return chunks


# ──────────────────────────────────────
# Search: Vector search (existing)
# ──────────────────────────────────────

def _vector_search(query: str, top_k: int = TOP_K) -> list[RetrievedChunk]:
    """Search using vector similarity via ChromaDB.

    Embeds the query and finds nearest neighbors by cosine distance.

    Args:
        query: user's question
        top_k: number of chunks to return

    Returns:
        List of RetrievedChunk sorted by cosine similarity descending.
    """
    model = _get_model()
    collection = get_chroma_collection()

    if collection.count() == 0:
        return []

    query_embedding = model.encode(query).tolist()

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    chunks: list[RetrievedChunk] = []
    for i in range(len(results["ids"][0])):
        chunk = RetrievedChunk(
            text=results["documents"][0][i],
            source_file=results["metadatas"][0][i]["source_file"],
            source_dir=results["metadatas"][0][i]["source_dir"],
            chunk_index=results["metadatas"][0][i]["chunk_index"],
            distance=results["distances"][0][i],
        )
        chunks.append(chunk)

    logger.debug("Vector search: query=%r, results=%d", query, len(chunks))
    return chunks


# ──────────────────────────────────────
# Fusion: Reciprocal Rank Fusion
# ──────────────────────────────────────

def _reciprocal_rank_fusion(
    result_lists: list[list[RetrievedChunk]],
    k: int = RRF_K,
    top_k: int = TOP_K,
) -> list[RetrievedChunk]:
    """Merge multiple ranked result lists using Reciprocal Rank Fusion.

    RRF_score(doc) = Σ 1 / (k + rank_i(doc))

    Args:
        result_lists: ranked results from each search method
        k: RRF constant (default 60)
        top_k: number of chunks to return

    Returns:
        Merged list of RetrievedChunk sorted by RRF score descending.
    """
    # chunk_key -> (rrf_score, best_rank, chunk_object)
    scores: dict[tuple[str, int], float] = {}
    best_chunks: dict[tuple[str, int], RetrievedChunk] = {}
    best_rank: dict[tuple[str, int], int] = {}

    for result_list in result_lists:
        for rank, chunk in enumerate(result_list, start=1):
            key = (chunk.source_file, chunk.chunk_index)
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)

            # Keep the chunk object from the list where it ranked highest
            if key not in best_rank or rank < best_rank[key]:
                best_rank[key] = rank
                best_chunks[key] = chunk

    if not scores:
        return []

    # Sort by RRF score descending, take top_k
    sorted_keys = sorted(scores, key=lambda x: scores[x], reverse=True)[:top_k]

    # Normalize scores to 0-1 for distance conversion
    max_score = scores[sorted_keys[0]]

    results: list[RetrievedChunk] = []
    for key in sorted_keys:
        chunk = best_chunks[key]
        normalized = scores[key] / max_score if max_score > 0 else 0.0
        chunk.distance = 1.0 - normalized
        results.append(chunk)

    return results


# ──────────────────────────────────────
# Fusion: Weighted Score Fusion
# ──────────────────────────────────────

def _weighted_score_fusion(
    vector_results: list[RetrievedChunk],
    bm25_results: list[RetrievedChunk],
    alpha: float = HYBRID_ALPHA,
    top_k: int = TOP_K,
) -> list[RetrievedChunk]:
    """Merge vector and BM25 results using weighted score combination.

    final_score = alpha * vector_similarity + (1 - alpha) * bm25_similarity

    Both score sets are min-max normalized to 0-1 before blending.
    Chunks appearing in only one list get 0.0 for the missing score.

    Args:
        vector_results: chunks from vector search
        bm25_results: chunks from BM25 search
        alpha: weight for vector scores (0.0 = pure BM25, 1.0 = pure vector)
        top_k: number of chunks to return

    Returns:
        Merged list sorted by weighted score descending.
    """
    def _min_max_normalize(chunks: list[RetrievedChunk]) -> dict[tuple[str, int], float]:
        """Normalize similarity scores to 0-1 via min-max."""
        if not chunks:
            return {}
        sims = [c.similarity for c in chunks]
        lo, hi = min(sims), max(sims)
        rng = hi - lo
        out: dict[tuple[str, int], float] = {}
        for c in chunks:
            key = (c.source_file, c.chunk_index)
            out[key] = (c.similarity - lo) / rng if rng > 0 else 1.0
        return out

    vec_scores = _min_max_normalize(vector_results)
    bm25_scores = _min_max_normalize(bm25_results)

    # Collect all unique chunk keys and their objects
    all_chunks: dict[tuple[str, int], RetrievedChunk] = {}
    for c in vector_results:
        all_chunks[(c.source_file, c.chunk_index)] = c
    for c in bm25_results:
        key = (c.source_file, c.chunk_index)
        if key not in all_chunks:
            all_chunks[key] = c

    # Compute weighted scores
    scored: list[tuple[float, tuple[str, int]]] = []
    for key in all_chunks:
        ws = alpha * vec_scores.get(key, 0.0) + (1.0 - alpha) * bm25_scores.get(key, 0.0)
        scored.append((ws, key))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:top_k]

    # Normalize final scores for distance field
    max_ws = top[0][0] if top else 1.0

    results: list[RetrievedChunk] = []
    for ws, key in top:
        chunk = all_chunks[key]
        chunk.distance = 1.0 - (ws / max_ws if max_ws > 0 else 0.0)
        results.append(chunk)

    return results


# ──────────────────────────────────────
# Re-ranking: Cross-Encoder
# ──────────────────────────────────────

def _rerank(
    query: str,
    chunks: list[RetrievedChunk],
    top_k: int = TOP_K,
) -> list[RetrievedChunk]:
    """Re-rank chunks using a cross-encoder model.

    The cross-encoder scores each (query, document) pair jointly, which is
    more accurate than bi-encoder similarity. Scores are normalized to 0-1
    and stored as distance = 1 - normalized_score.

    Args:
        query: user's question
        chunks: candidate chunks from RRF fusion
        top_k: number of chunks to return after re-ranking

    Returns:
        Top-k chunks re-ranked by cross-encoder score descending.
    """
    if len(chunks) <= top_k:
        logger.debug("Rerank skipped: %d candidates <= top_k=%d", len(chunks), top_k)
        return chunks

    t0 = time.perf_counter()
    model = _get_cross_encoder()

    # Batch predict — all pairs at once
    pairs = [[query, chunk.text] for chunk in chunks]
    ce_scores: list[float] = model.predict(pairs).tolist()

    # Sort by cross-encoder score descending
    scored = sorted(zip(ce_scores, chunks), key=lambda x: x[0], reverse=True)[:top_k]

    # Normalize scores to 0-1
    max_score = scored[0][0]
    min_score = scored[-1][0]
    score_range = max_score - min_score

    results: list[RetrievedChunk] = []
    for score, chunk in scored:
        normalized = (score - min_score) / score_range if score_range > 0 else 1.0
        chunk.distance = 1.0 - normalized
        results.append(chunk)

    elapsed = time.perf_counter() - t0
    logger.info("Re-ranked %d -> %d chunks in %.2fs", len(chunks), len(results), elapsed)

    return results


# ──────────────────────────────────────
# Hybrid search (vector + BM25 + fusion)
# ──────────────────────────────────────

def _hybrid_search(query: str, top_k: int, timings: dict[str, float]) -> list[RetrievedChunk]:
    """Run both search methods and fuse results.

    Args:
        query: user's question
        top_k: number of fused chunks to return
        timings: dict to populate with step durations (mutated in place)

    Returns:
        Fused chunks list.
    """
    cfg = _runtime_config
    candidate_k = top_k * SEARCH_CANDIDATE_MULTIPLIER

    # Vector search
    t0 = time.perf_counter()
    try:
        vector_results = _vector_search(query, candidate_k)
    except Exception:
        logger.warning("Vector search failed, falling back to BM25-only", exc_info=True)
        vector_results = []
    timings["vector"] = time.perf_counter() - t0

    # BM25 search
    t0 = time.perf_counter()
    try:
        bm25_results = _bm25_search(query, candidate_k)
    except Exception:
        logger.warning("BM25 search failed, falling back to vector-only", exc_info=True)
        bm25_results = []
    timings["bm25"] = time.perf_counter() - t0

    # If both failed, return empty
    if not vector_results and not bm25_results:
        timings["fusion"] = 0.0
        return []

    # Single source fallback — no fusion needed
    if not vector_results:
        timings["fusion"] = 0.0
        return bm25_results[:top_k]
    if not bm25_results:
        timings["fusion"] = 0.0
        return vector_results[:top_k]

    # Fusion
    t0 = time.perf_counter()
    fusion = cfg["fusion_method"]

    if fusion == "weighted":
        chunks = _weighted_score_fusion(
            vector_results, bm25_results,
            alpha=cfg["hybrid_alpha"], top_k=top_k,
        )
    else:  # rrf (default)
        chunks = _reciprocal_rank_fusion(
            [vector_results, bm25_results], top_k=top_k,
        )
    timings["fusion"] = time.perf_counter() - t0

    # Overlap logging
    vec_keys = {(c.source_file, c.chunk_index) for c in vector_results}
    bm25_keys = {(c.source_file, c.chunk_index) for c in bm25_results}
    overlap = len(vec_keys & bm25_keys)

    logger.info(
        "Vector: %d chunks, BM25: %d chunks, merged: %d unique (fusion=%s)",
        len(vector_results), len(bm25_results), len(chunks), fusion,
    )
    if overlap:
        logger.info("%d chunks found by both search methods", overlap)

    return chunks


# ──────────────────────────────────────
# Public API (unchanged interface)
# ──────────────────────────────────────

def retrieve(query: str, top_k: int = TOP_K) -> list[RetrievedChunk]:
    """
    Find top-k most relevant chunks using the configured search strategy.

    Strategy is controlled by runtime config (defaults from config.py):
      - vector_only: semantic search only
      - bm25_only: keyword search only
      - hybrid: vector + BM25 → fusion (RRF or weighted) → optional rerank

    Args:
        query: user's question
        top_k: number of chunks to return

    Returns:
        List of RetrievedChunk, sorted by relevance descending
    """
    cfg = _runtime_config
    strategy = cfg["search_strategy"]
    rerank_on = cfg["rerank_enabled"]
    timings: dict[str, float] = {}

    logger.info("Retrieve: strategy=%s, fusion=%s, rerank=%s",
                strategy, cfg["fusion_method"], rerank_on)

    # Determine how many candidates the fusion step should return
    fusion_top_k = top_k * RERANK_CANDIDATE_MULTIPLIER if rerank_on else top_k

    # Search phase
    t_total = time.perf_counter()

    if strategy == "vector_only":
        t0 = time.perf_counter()
        chunks = _vector_search(query, fusion_top_k if rerank_on else top_k)
        timings["vector"] = time.perf_counter() - t0

    elif strategy == "bm25_only":
        t0 = time.perf_counter()
        chunks = _bm25_search(query, fusion_top_k if rerank_on else top_k)
        timings["bm25"] = time.perf_counter() - t0

    else:  # hybrid
        chunks = _hybrid_search(query, fusion_top_k, timings)

    # Re-rank
    if rerank_on and len(chunks) > top_k:
        t0 = time.perf_counter()
        chunks = _rerank(query, chunks, top_k=top_k)
        timings["rerank"] = time.perf_counter() - t0

    timings["total"] = time.perf_counter() - t_total

    # Timing breakdown
    parts = [f"{k}: {v * 1000:.0f}ms" for k, v in timings.items()]
    logger.info("Timing — %s", ", ".join(parts))

    return chunks[:top_k]


def format_context(chunks: list[RetrievedChunk]) -> str:
    """
    Format retrieved chunks into a context string to send to Claude.
    Each chunk includes its source file for citation.
    """
    if not chunks:
        return "(No related documents found.)"

    parts = []
    for i, chunk in enumerate(chunks, 1):
        parts.append(
            f"--- Source [{i}]: {chunk.source_file} (similarity: {chunk.similarity:.2f}) ---\n"
            f"{chunk.text}\n"
        )
    return "\n".join(parts)


def get_unique_sources(chunks: list[RetrievedChunk]) -> list[str]:
    """Get list of unique source files."""
    seen: set[str] = set()
    sources: list[str] = []
    for chunk in chunks:
        if chunk.source_file not in seen:
            seen.add(chunk.source_file)
            sources.append(chunk.source_file)
    return sources
