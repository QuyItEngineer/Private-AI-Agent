"""
Benchmark — Compare search strategies on the real wiki collection.

Usage:
    python -m tests.benchmark_search

Compares vector_only, bm25_only, and hybrid strategies across a set of
domain-relevant queries. Measures latency, source diversity, top-1 similarity,
and inter-method overlap. Results are printed as a table and saved to
tests/benchmark_results.json.
"""

import json
import sys
import time
from pathlib import Path

# Ensure project root is on sys.path when run as module
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from retriever import (
    RetrievedChunk,
    _vector_search,
    _bm25_search,
    retrieve,
    get_unique_sources,
    update_search_config,
    _runtime_config,
)
from config import TOP_K

# ──────────────────────────────────────
# Test queries (mix English + Vietnamese, domain-relevant)
# ──────────────────────────────────────

TEST_QUERIES = [
    "API authentication flow",
    "error code 403 handling",
    "database migration steps",
    "cấu hình nginx reverse proxy",
    "function getUserPermissions",
    "JWT token expiry configuration",
    "Docker compose setup",
    "CI/CD pipeline stages",
    "rate limiting configuration",
    "WebSocket connection management",
    "Redis caching strategy",
    "GraphQL schema definition",
    "backup and restore procedure",
    "SSL certificate configuration",
    "deploy ứng dụng Kubernetes",
    "OAuth2 authorization flow",
    "monitoring and alerting setup",
    "logging middleware for debugging",
    "environment variables configuration",
    "notification system architecture",
]

STRATEGIES = ["vector_only", "bm25_only", "hybrid"]


def _chunk_keys(chunks: list[RetrievedChunk]) -> set[tuple[str, int]]:
    return {(c.source_file, c.chunk_index) for c in chunks}


def _jaccard(set_a: set, set_b: set) -> float:
    if not set_a and not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def run_benchmark(top_k: int = TOP_K) -> dict:
    """Run all queries across all strategies and collect metrics."""
    # Save current config to restore later
    saved = dict(_runtime_config)

    results: dict[str, list[dict]] = {s: [] for s in STRATEGIES}
    overlap_data: list[dict] = []

    print(f"\nRunning benchmark: {len(TEST_QUERIES)} queries × {len(STRATEGIES)} strategies (top_k={top_k})")
    print("=" * 80)

    for qi, query in enumerate(TEST_QUERIES, 1):
        print(f"  [{qi:2d}/{len(TEST_QUERIES)}] {query[:60]}")
        strategy_results: dict[str, list[RetrievedChunk]] = {}

        for strategy in STRATEGIES:
            update_search_config(strategy=strategy, rerank_enabled=False)

            t0 = time.perf_counter()
            chunks = retrieve(query, top_k=top_k)
            latency_ms = (time.perf_counter() - t0) * 1000

            top1_sim = chunks[0].similarity if chunks else 0.0
            num_sources = len(get_unique_sources(chunks))

            results[strategy].append({
                "query": query,
                "latency_ms": round(latency_ms, 1),
                "num_results": len(chunks),
                "num_sources": num_sources,
                "top1_similarity": round(top1_sim, 4),
            })
            strategy_results[strategy] = chunks

        # Compute overlap between vector and BM25
        vec_keys = _chunk_keys(strategy_results.get("vector_only", []))
        bm25_keys = _chunk_keys(strategy_results.get("bm25_only", []))
        jaccard = _jaccard(vec_keys, bm25_keys)

        overlap_data.append({
            "query": query,
            "jaccard": round(jaccard, 4),
            "shared_chunks": len(vec_keys & bm25_keys),
            "total_unique": len(vec_keys | bm25_keys),
        })

    # Restore config
    _runtime_config.update(saved)
    return {"results": results, "overlap": overlap_data}


def print_summary(data: dict):
    """Print formatted summary tables."""
    results = data["results"]
    overlap = data["overlap"]

    # Strategy comparison
    print("\n" + "=" * 80)
    print("STRATEGY COMPARISON")
    print("=" * 80)
    header = f"{'Strategy':<15} {'Avg Latency':>12} {'Avg Sources':>12} {'Avg Top-1 Sim':>14}"
    print(header)
    print("-" * len(header))

    for strategy in STRATEGIES:
        rows = results[strategy]
        avg_lat = sum(r["latency_ms"] for r in rows) / len(rows)
        avg_src = sum(r["num_sources"] for r in rows) / len(rows)
        avg_sim = sum(r["top1_similarity"] for r in rows) / len(rows)
        print(f"{strategy:<15} {avg_lat:>10.1f}ms {avg_src:>12.1f} {avg_sim:>14.4f}")

    # Overlap analysis
    print("\n" + "=" * 80)
    print("VECTOR ↔ BM25 OVERLAP ANALYSIS")
    print("=" * 80)
    avg_jaccard = sum(o["jaccard"] for o in overlap) / len(overlap)
    avg_shared = sum(o["shared_chunks"] for o in overlap) / len(overlap)

    print(f"  Average Jaccard similarity: {avg_jaccard:.4f}")
    print(f"  Average shared chunks:      {avg_shared:.1f} / {results['vector_only'][0]['num_results']}")

    # Low-overlap queries (where hybrid helps most)
    low_overlap = [o for o in overlap if o["jaccard"] < 0.2]
    if low_overlap:
        print(f"\n  Low-overlap queries ({len(low_overlap)}) — hybrid helps most here:")
        for o in low_overlap[:5]:
            print(f"    • {o['query'][:50]} (jaccard={o['jaccard']:.3f})")

    # Alpha recommendation
    print("\n" + "=" * 80)
    print("ALPHA RECOMMENDATION")
    print("=" * 80)
    if avg_jaccard < 0.2:
        rec = "0.5-0.6 (low overlap: both methods find different relevant content)"
    elif avg_jaccard < 0.4:
        rec = "0.6-0.7 (moderate overlap: vector slightly preferred, BM25 adds value)"
    else:
        rec = "0.7-0.8 (high overlap: vector dominant, BM25 provides marginal diversity)"
    print(f"  Based on avg Jaccard={avg_jaccard:.3f}: recommended alpha = {rec}")


def save_results(data: dict, path: Path):
    """Save benchmark results to JSON."""
    output = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "num_queries": len(TEST_QUERIES),
        **data,
        "summary": {},
    }
    for strategy in STRATEGIES:
        rows = data["results"][strategy]
        output["summary"][strategy] = {
            "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / len(rows), 1),
            "avg_top1_similarity": round(sum(r["top1_similarity"] for r in rows) / len(rows), 4),
            "avg_num_sources": round(sum(r["num_sources"] for r in rows) / len(rows), 1),
        }
    overlap = data["overlap"]
    output["summary"]["avg_jaccard"] = round(
        sum(o["jaccard"] for o in overlap) / len(overlap), 4
    )

    path.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n  Results saved to: {path}")


def main():
    data = run_benchmark()
    print_summary(data)
    out_path = Path(__file__).parent / "benchmark_results.json"
    save_results(data, out_path)


if __name__ == "__main__":
    main()
