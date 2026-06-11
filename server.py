"""
Server — FastAPI backend for the RAG Agent.

Endpoints:
  POST /api/ask            — ask the agent, returns JSON
  POST /api/reindex        — re-index documents
  GET  /api/search-config  — current search pipeline config
  POST /api/search-config  — update search strategy/alpha/rerank at runtime
  GET  /api/info           — model & wiki info
  GET  /                   — serve frontend
"""

import logging
import traceback
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import uvicorn

from agent import ask
from indexer import index_all
from retriever import get_search_config, update_search_config
from config import WIKI_DIR, GEMINI_MODEL

# --- Logging ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("rag_agent.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("rag-agent")

# --- App ---
app = FastAPI(title="Cung AI Agent")

TEMPLATES_DIR = Path(__file__).parent / "templates"


# --- Models ---
class QueryRequest(BaseModel):
    query: str
    top_k: int = 5


class SourceChunk(BaseModel):
    source_file: str
    chunk_index: int
    similarity: float


class QueryResponse(BaseModel):
    answer: str
    sources: list[str]
    chunks: list[SourceChunk]
    input_tokens: int
    output_tokens: int
    model: str


class ErrorResponse(BaseModel):
    error: str
    detail: str = ""


class SearchConfigRequest(BaseModel):
    strategy: str | None = None          # "vector_only" | "bm25_only" | "hybrid"
    alpha: float | None = None           # 0.0 - 1.0
    rerank_enabled: bool | None = None
    fusion_method: str | None = None     # "rrf" | "weighted"


# --- Routes ---
@app.post("/api/ask")
async def api_ask(req: QueryRequest):
    if not req.query.strip():
        return {"error": "Please enter a question."}

    try:
        logger.info(f"Query: {req.query}")
        result = ask(req.query, top_k=req.top_k)

        chunks = [
            SourceChunk(
                source_file=c.source_file,
                chunk_index=c.chunk_index,
                similarity=round(c.similarity, 3),
            )
            for c in result.chunks
        ]

        logger.info(f"OK — {result.total_input_tokens} in / {result.total_output_tokens} out")
        return QueryResponse(
            answer=result.answer,
            sources=result.sources,
            chunks=chunks,
            input_tokens=result.total_input_tokens,
            output_tokens=result.total_output_tokens,
            model=GEMINI_MODEL,
        )

    except ValueError as e:
        logger.error(f"Config error: {e}")
        return {"error": str(e)}
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"Unexpected error: {tb}")
        return {"error": str(e), "detail": tb}


@app.post("/api/reindex")
async def api_reindex():
    try:
        logger.info("Re-indexing all documents...")
        index_all(force=True)
        logger.info("Re-index complete.")
        return {"status": "ok", "message": "Indexing complete."}
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"Index error: {tb}")
        return {"error": str(e), "detail": tb}


@app.get("/api/search-config")
async def get_config():
    return get_search_config()


@app.post("/api/search-config")
async def post_config(req: SearchConfigRequest):
    try:
        updated = update_search_config(
            strategy=req.strategy,
            alpha=req.alpha,
            rerank_enabled=req.rerank_enabled,
            fusion_method=req.fusion_method,
        )
        return updated
    except ValueError as e:
        return {"error": str(e)}


@app.get("/api/info")
async def api_info():
    return {
        "model": GEMINI_MODEL,
        "wiki_dir": str(WIKI_DIR),
    }


# --- Serve frontend ---
@app.get("/")
async def serve_index():
    return FileResponse(TEMPLATES_DIR / "index.html")


# Serve CSS/JS from templates/ at root level (styles.css, app.js)
app.mount("/", StaticFiles(directory=TEMPLATES_DIR), name="static")


# --- Main ---
if __name__ == "__main__":
    from watcher import WikiChangeHandler
    from watchdog.observers import Observer

    handler = WikiChangeHandler()
    observer = Observer()
    wiki_path = str(WIKI_DIR)
    WIKI_DIR.mkdir(parents=True, exist_ok=True)
    observer.schedule(handler, wiki_path, recursive=True)
    observer.start()
    logger.info(f"File watcher started: {wiki_path}/")

    try:
        uvicorn.run(app, host="0.0.0.0", port=7860)
    finally:
        observer.stop()
        observer.join()
