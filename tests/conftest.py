"""
Shared pytest fixtures for the RAG agent test suite.

Provides:
  - sample_chunks: 20 fake RetrievedChunk objects with diverse content
  - populated_collection: temporary ChromaDB collection with sample data
  - original_config: auto-restores retriever runtime config after each test
"""

import pytest

from retriever import RetrievedChunk, _runtime_config


# ──────────────────────────────────────
# Fixture: sample chunks (no DB needed)
# ──────────────────────────────────────

_SAMPLE_TEXTS = [
    "API authentication uses JWT tokens with a 24-hour expiry period.",
    "The database migration script handles schema changes for PostgreSQL.",
    "Error code 403 indicates the user lacks sufficient permissions.",
    "Nginx reverse proxy configuration requires upstream and server blocks.",
    "The getUserPermissions function returns a list of role-based access controls.",
    "Cấu hình SSL certificate cho domain chính và subdomain.",
    "Rate limiting is set to 100 requests per minute per API key.",
    "Docker compose file defines services for web, worker, and redis.",
    "Hướng dẫn deploy ứng dụng lên Kubernetes cluster.",
    "The CI/CD pipeline runs unit tests, lint checks, and builds Docker images.",
    "WebSocket connections are managed through a dedicated connection pool.",
    "Caching strategy uses Redis with a TTL of 300 seconds for API responses.",
    "The logging middleware captures request/response pairs for debugging.",
    "GraphQL schema defines queries for users, projects, and permissions.",
    "Backup procedure runs daily at 2 AM UTC via a cron job.",
    "Environment variables are loaded from .env files using python-dotenv.",
    "The search index is rebuilt incrementally when documents change.",
    "OAuth2 flow supports authorization code and client credentials grants.",
    "Monitoring stack includes Prometheus, Grafana, and AlertManager.",
    "Hệ thống notification gửi email và push notification qua Firebase.",
]


@pytest.fixture
def sample_chunks() -> list[RetrievedChunk]:
    """20 fake RetrievedChunk objects with diverse text content."""
    return [
        RetrievedChunk(
            text=text,
            source_file=f"doc_{i // 5}.md",
            source_dir="wiki",
            chunk_index=i,
            distance=0.1 + (i * 0.04),  # spread across 0.1 - 0.86
        )
        for i, text in enumerate(_SAMPLE_TEXTS)
    ]


# ──────────────────────────────────────
# Fixture: populated ChromaDB collection
# ──────────────────────────────────────

@pytest.fixture
def populated_collection(tmp_path):
    """Temporary ChromaDB collection with embedded sample documents.

    Uses a real SentenceTransformer model — slow on first run,
    cached afterward. Collection is cleaned up automatically via tmp_path.
    """
    import chromadb
    from sentence_transformers import SentenceTransformer
    from config import EMBEDDING_MODEL

    model = SentenceTransformer(EMBEDDING_MODEL)
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma_test"))
    collection = client.get_or_create_collection(
        name="test_docs",
        metadata={"hnsw:space": "cosine"},
    )

    ids, documents, metadatas, embeddings = [], [], [], []
    for i, text in enumerate(_SAMPLE_TEXTS):
        ids.append(f"chunk_{i}")
        documents.append(text)
        metadatas.append({
            "source_file": f"doc_{i // 5}.md",
            "source_dir": "wiki",
            "chunk_index": i,
            "file_type": ".md",
        })
        embeddings.append(model.encode(text).tolist())

    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )

    return collection


# ──────────────────────────────────────
# Fixture: backup/restore runtime config
# ──────────────────────────────────────

@pytest.fixture(autouse=True)
def original_config():
    """Save and restore retriever runtime config around every test."""
    saved = dict(_runtime_config)
    yield saved
    _runtime_config.update(saved)
