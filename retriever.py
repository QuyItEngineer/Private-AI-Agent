"""
Retriever — Search for related chunks from ChromaDB.

Flow:
  1. Embed the query using the same all-MiniLM-L6-v2 model
  2. Query ChromaDB -> top-k nearest chunks (cosine similarity)
  3. Return chunks with metadata + similarity scores
"""

from dataclasses import dataclass
from sentence_transformers import SentenceTransformer

from config import EMBEDDING_MODEL, TOP_K
from indexer import get_chroma_collection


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


# Cache model to avoid reloading on each query
_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model


def retrieve(query: str, top_k: int = TOP_K) -> list[RetrievedChunk]:
    """
    Find top-k most relevant chunks for the query.

    Args:
        query: user's question
        top_k: number of chunks to return

    Returns:
        List of RetrievedChunk, sorted by similarity descending
    """
    model = _get_model()
    collection = get_chroma_collection()

    # Check if collection has data
    if collection.count() == 0:
        return []

    # Embed the query
    query_embedding = model.encode(query).tolist()

    # Query ChromaDB
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    # Parse results
    chunks = []
    for i in range(len(results["ids"][0])):
        chunk = RetrievedChunk(
            text=results["documents"][0][i],
            source_file=results["metadatas"][0][i]["source_file"],
            source_dir=results["metadatas"][0][i]["source_dir"],
            chunk_index=results["metadatas"][0][i]["chunk_index"],
            distance=results["distances"][0][i],
        )
        chunks.append(chunk)

    return chunks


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
    seen = set()
    sources = []
    for chunk in chunks:
        if chunk.source_file not in seen:
            seen.add(chunk.source_file)
            sources.append(chunk.source_file)
    return sources
