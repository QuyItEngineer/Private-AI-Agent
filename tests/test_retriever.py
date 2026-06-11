"""
Unit tests for retriever.py — search, fusion, rerank, and strategy routing.

Tests that need a real ChromaDB collection use the `populated_collection` fixture
which creates a temporary collection with 20 sample documents.

Tests for pure functions (RRF, weighted fusion, rerank skip) use `sample_chunks`
and don't touch the database.
"""

import pytest
from unittest.mock import patch, MagicMock

from retriever import (
    RetrievedChunk,
    _reciprocal_rank_fusion,
    _weighted_score_fusion,
    _rerank,
    _vector_search,
    _bm25_search,
    retrieve,
    update_search_config,
    _runtime_config,
)
from config import TOP_K


# ──────────────────────────────────────
# Helpers
# ──────────────────────────────────────

def _make_chunk(source_file: str, chunk_index: int, distance: float = 0.2, text: str = "") -> RetrievedChunk:
    return RetrievedChunk(
        text=text or f"chunk {source_file}:{chunk_index}",
        source_file=source_file,
        source_dir="wiki",
        chunk_index=chunk_index,
        distance=distance,
    )


# ──────────────────────────────────────
# Vector search
# ──────────────────────────────────────

class TestVectorSearch:
    def test_vector_search_returns_results(self, populated_collection):
        """Vector search on a populated collection returns non-empty results."""
        with patch("retriever.get_chroma_collection", return_value=populated_collection):
            results = _vector_search("authentication JWT token", top_k=5)
        assert len(results) > 0
        assert all(isinstance(c, RetrievedChunk) for c in results)

    def test_vector_search_empty_collection(self, tmp_path):
        """Vector search on empty collection returns []."""
        import chromadb
        client = chromadb.PersistentClient(path=str(tmp_path / "empty"))
        empty = client.get_or_create_collection("empty", metadata={"hnsw:space": "cosine"})
        with patch("retriever.get_chroma_collection", return_value=empty):
            results = _vector_search("anything", top_k=5)
        assert results == []


# ──────────────────────────────────────
# BM25 search
# ──────────────────────────────────────

class TestBM25Search:
    def test_bm25_search_returns_results(self, populated_collection):
        """BM25 search finds keyword matches."""
        with patch("retriever.get_chroma_collection", return_value=populated_collection):
            # Force BM25 index rebuild by resetting cache
            import retriever
            retriever._bm25_index = None
            retriever._bm25_doc_count = 0
            results = _bm25_search("nginx reverse proxy configuration", top_k=5)
        assert len(results) > 0
        assert all(isinstance(c, RetrievedChunk) for c in results)


# ──────────────────────────────────────
# RRF Fusion
# ──────────────────────────────────────

class TestRRFFusion:
    def test_rrf_merges_correctly(self):
        """RRF merges two lists and returns sorted results."""
        list_a = [_make_chunk("a.md", 0, 0.1), _make_chunk("a.md", 1, 0.2), _make_chunk("a.md", 2, 0.3)]
        list_b = [_make_chunk("b.md", 0, 0.1), _make_chunk("b.md", 1, 0.2), _make_chunk("a.md", 2, 0.15)]

        merged = _reciprocal_rank_fusion([list_a, list_b], k=60, top_k=5)

        assert len(merged) > 0
        # All unique chunks from both lists should appear (up to top_k)
        keys = {(c.source_file, c.chunk_index) for c in merged}
        assert len(keys) == len(merged)  # no duplicates

    def test_rrf_overlap_boosts_score(self):
        """A chunk in both lists should rank higher than one in only one list."""
        # shared_chunk appears at rank 1 in both lists
        shared = _make_chunk("shared.md", 0, 0.1)
        only_a = _make_chunk("only_a.md", 0, 0.05)
        only_b = _make_chunk("only_b.md", 0, 0.05)

        list_a = [shared, only_a]
        list_b = [
            _make_chunk("shared.md", 0, 0.1),  # same chunk, different object
            only_b,
        ]

        merged = _reciprocal_rank_fusion([list_a, list_b], k=60, top_k=5)

        # shared.md:0 should be first (highest RRF score due to double contribution)
        assert merged[0].source_file == "shared.md"
        assert merged[0].chunk_index == 0

    def test_rrf_empty_lists(self):
        """RRF with empty input returns []."""
        assert _reciprocal_rank_fusion([[], []], k=60, top_k=5) == []
        assert _reciprocal_rank_fusion([], k=60, top_k=5) == []


# ──────────────────────────────────────
# Weighted Score Fusion
# ──────────────────────────────────────

class TestWeightedFusion:
    def test_alpha_one_equals_vector_only(self):
        """alpha=1.0 should rank purely by vector scores."""
        vec = [_make_chunk("v.md", 0, 0.1), _make_chunk("v.md", 1, 0.3)]  # sim 0.9, 0.7
        bm25 = [_make_chunk("b.md", 0, 0.0), _make_chunk("b.md", 1, 0.1)]  # sim 1.0, 0.9

        result = _weighted_score_fusion(vec, bm25, alpha=1.0, top_k=5)

        # With alpha=1.0, BM25 scores are zeroed out. Vector chunk v.md:0 (sim=0.9)
        # should rank above v.md:1 (sim=0.7). BM25-only chunks get 0.
        result_keys = [(c.source_file, c.chunk_index) for c in result]
        assert result_keys[0] == ("v.md", 0)
        assert result_keys[1] == ("v.md", 1)

    def test_alpha_zero_equals_bm25_only(self):
        """alpha=0.0 should rank purely by BM25 scores."""
        vec = [_make_chunk("v.md", 0, 0.0)]  # sim 1.0 — great vector score
        bm25 = [_make_chunk("b.md", 0, 0.1), _make_chunk("b.md", 1, 0.3)]  # sim 0.9, 0.7

        result = _weighted_score_fusion(vec, bm25, alpha=0.0, top_k=5)

        # With alpha=0.0, vector scores are zeroed. BM25 chunk b.md:0 should be first.
        assert result[0].source_file == "b.md"
        assert result[0].chunk_index == 0


# ──────────────────────────────────────
# Re-ranking
# ──────────────────────────────────────

class TestRerank:
    def test_rerank_reduces_candidates(self, sample_chunks):
        """Rerank should reduce 10 candidates down to 5."""
        candidates = sample_chunks[:10]
        with patch("retriever._get_cross_encoder") as mock_ce:
            # Simulate cross-encoder scores (descending quality)
            import numpy as np
            mock_model = MagicMock()
            mock_model.predict.return_value = np.array(
                [9.0, 8.0, 7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0, 0.0]
            )
            mock_ce.return_value = mock_model

            result = _rerank("test query", candidates, top_k=5)

        assert len(result) == 5
        # Should be sorted by CE score descending → first candidate keeps rank 1
        assert result[0].distance == 0.0  # highest score → distance 0

    def test_rerank_skip_when_few_candidates(self, sample_chunks):
        """Rerank is skipped when candidates <= top_k."""
        candidates = sample_chunks[:3]
        # No mock needed — _rerank should short-circuit
        result = _rerank("test query", candidates, top_k=5)
        assert result is candidates  # same object, untouched

    def test_rerank_skip_when_disabled(self, populated_collection):
        """With rerank disabled, retrieve() should not call _rerank."""
        update_search_config(rerank_enabled=False, strategy="hybrid")
        with patch("retriever.get_chroma_collection", return_value=populated_collection), \
             patch("retriever._rerank") as mock_rerank:
            import retriever
            retriever._bm25_index = None
            retriever._bm25_doc_count = 0
            retrieve("authentication", top_k=3)
        mock_rerank.assert_not_called()


# ──────────────────────────────────────
# Strategy routing
# ──────────────────────────────────────

class TestRetrieveStrategy:
    def test_retrieve_strategy_vector_only(self, populated_collection):
        """vector_only strategy should only call _vector_search."""
        update_search_config(strategy="vector_only", rerank_enabled=False)
        with patch("retriever.get_chroma_collection", return_value=populated_collection), \
             patch("retriever._bm25_search", wraps=_bm25_search) as mock_bm25:
            results = retrieve("authentication", top_k=3)
        assert len(results) > 0
        mock_bm25.assert_not_called()

    def test_retrieve_strategy_hybrid_returns_results(self, populated_collection):
        """Default hybrid strategy returns results."""
        update_search_config(strategy="hybrid", rerank_enabled=False)
        with patch("retriever.get_chroma_collection", return_value=populated_collection):
            import retriever
            retriever._bm25_index = None
            retriever._bm25_doc_count = 0
            results = retrieve("JWT authentication tokens", top_k=5)
        assert len(results) > 0
        assert len(results) <= 5

    def test_retrieve_empty_collection(self, tmp_path):
        """Empty collection returns [] regardless of strategy."""
        import chromadb
        client = chromadb.PersistentClient(path=str(tmp_path / "empty"))
        empty = client.get_or_create_collection("empty", metadata={"hnsw:space": "cosine"})

        update_search_config(strategy="hybrid", rerank_enabled=False)
        with patch("retriever.get_chroma_collection", return_value=empty):
            import retriever
            retriever._bm25_index = None
            retriever._bm25_doc_count = 0
            results = retrieve("anything", top_k=5)
        assert results == []
