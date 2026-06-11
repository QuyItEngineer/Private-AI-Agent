"""
Tests for config.py — validate all settings have legal values.
"""

import pytest

import config
from retriever import (
    VALID_STRATEGIES,
    VALID_FUSION_METHODS,
    update_search_config,
)


class TestConfigDefaults:
    """Verify config.py values are within valid ranges."""

    def test_search_strategy_valid(self):
        assert config.SEARCH_STRATEGY in VALID_STRATEGIES

    def test_hybrid_alpha_range(self):
        assert 0.0 <= config.HYBRID_ALPHA <= 1.0

    def test_fusion_method_valid(self):
        assert config.FUSION_METHOD in VALID_FUSION_METHODS

    def test_rrk_k_positive(self):
        assert config.RRF_K > 0

    def test_top_k_positive(self):
        assert config.TOP_K > 0

    def test_rerank_candidate_multiplier_min(self):
        assert config.RERANK_CANDIDATE_MULTIPLIER >= 1

    def test_search_candidate_multiplier_min(self):
        assert config.SEARCH_CANDIDATE_MULTIPLIER >= 1

    def test_chunk_size_positive(self):
        assert config.CHUNK_SIZE > 0

    def test_chunk_overlap_less_than_size(self):
        assert config.CHUNK_OVERLAP < config.CHUNK_SIZE


class TestRuntimeConfigValidation:
    """Verify update_search_config rejects invalid values."""

    def test_invalid_strategy_raises(self):
        with pytest.raises(ValueError, match="strategy"):
            update_search_config(strategy="invalid")

    def test_alpha_too_high_raises(self):
        with pytest.raises(ValueError, match="alpha"):
            update_search_config(alpha=1.5)

    def test_alpha_negative_raises(self):
        with pytest.raises(ValueError, match="alpha"):
            update_search_config(alpha=-0.1)

    def test_invalid_fusion_method_raises(self):
        with pytest.raises(ValueError, match="fusion_method"):
            update_search_config(fusion_method="magic")

    def test_valid_update_succeeds(self):
        result = update_search_config(
            strategy="vector_only", alpha=0.5,
            fusion_method="weighted", rerank_enabled=False,
        )
        assert result["search_strategy"] == "vector_only"
        assert result["hybrid_alpha"] == 0.5
        assert result["fusion_method"] == "weighted"
        assert result["rerank_enabled"] is False
