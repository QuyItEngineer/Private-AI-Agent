"""
Indexer — Document Loading, Chunking, Embedding, and storing in ChromaDB.

Flow:
  1. Read all .md, .xlsx, .doc/.docx files from wiki/
  2. Split into small chunks (~800 tokens, overlap 100)
  3. Embed each chunk using all-MiniLM-L6-v2 (runs locally)
  4. Store in ChromaDB with metadata (source file, file type, timestamp)
"""

import hashlib
import time
from pathlib import Path
from typing import Generator

import chromadb
from sentence_transformers import SentenceTransformer

from config import (
    WIKI_DIR,
    CHROMA_DIR,
    EMBEDDING_MODEL,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
)


# ──────────────────────────────────────
# 1. Document Loaders
# ──────────────────────────────────────

def load_markdown(file_path: Path) -> str:
    """Read a .md file."""
    return file_path.read_text(encoding="utf-8")


def load_docx(file_path: Path) -> str:
    """Read a .doc/.docx file using python-docx."""
    from docx import Document
    doc = Document(str(file_path))
    return "\n".join(para.text for para in doc.paragraphs if para.text.strip())


def load_xlsx(file_path: Path) -> str:
    """Read a .xlsx file — convert each sheet to table-formatted text."""
    from openpyxl import load_workbook
    wb = load_workbook(str(file_path), data_only=True)
    parts = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        parts.append(f"## Sheet: {sheet_name}")
        for row in ws.iter_rows(values_only=True):
            cells = [str(c) if c is not None else "" for c in row]
            parts.append(" | ".join(cells))
    return "\n".join(parts)


def load_document(file_path: Path) -> str | None:
    """Load a document based on its extension."""
    ext = file_path.suffix.lower()
    loaders = {
        ".md": load_markdown,
        ".docx": load_docx,
        ".doc": load_docx,
        ".xlsx": load_xlsx,
    }
    loader = loaders.get(ext)
    if loader is None:
        print(f"  Warning: Skipping (unsupported format): {file_path.name}")
        return None
    try:
        return loader(file_path)
    except Exception as e:
        print(f"  Error reading {file_path.name}: {e}")
        return None


# ──────────────────────────────────────
# 2. Chunking
# ──────────────────────────────────────

def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> Generator[str, None, None]:
    """
    Split text into chunks by character count (chunk_size * 4 ~ tokens).
    Overlap preserves context between adjacent chunks.
    """
    char_size = chunk_size * 4  # estimate: 1 token ~ 4 characters
    char_overlap = overlap * 4
    start = 0
    while start < len(text):
        end = start + char_size
        chunk = text[start:end]
        if chunk.strip():
            yield chunk.strip()
        start += char_size - char_overlap


# ──────────────────────────────────────
# 3. Embedding + ChromaDB
# ──────────────────────────────────────

def get_embedding_model() -> SentenceTransformer:
    """Load embedding model (cached after first call)."""
    print(f"  Loading embedding model: {EMBEDDING_MODEL}...")
    model = SentenceTransformer(EMBEDDING_MODEL)
    print(f"  Model loaded.")
    return model


def get_chroma_collection(collection_name: str = "wiki_docs") -> chromadb.Collection:
    """Initialize or open a ChromaDB collection."""
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )
    return collection


def make_chunk_id(file_path: str, chunk_index: int) -> str:
    """Generate a unique ID for each chunk."""
    raw = f"{file_path}::chunk_{chunk_index}"
    return hashlib.md5(raw.encode()).hexdigest()


# ──────────────────────────────────────
# 4. Main Indexing
# ──────────────────────────────────────

def index_all(wiki_dir: Path = WIKI_DIR, force: bool = False):
    """
    Index all documents in wiki/.

    Args:
        wiki_dir: directory containing documents
        force: True = delete old index and re-index from scratch
    """
    print("=" * 50)
    print("INDEXING PIPELINE")
    print("=" * 50)

    # Initialize
    model = get_embedding_model()
    collection = get_chroma_collection()

    if force:
        print("  Force re-index: deleting old collection...")
        client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        client.delete_collection("wiki_docs")
        collection = get_chroma_collection()

    # Find all files
    extensions = {".md", ".docx", ".doc", ".xlsx"}
    files = [f for f in wiki_dir.rglob("*") if f.suffix.lower() in extensions]
    print(f"\n  Found {len(files)} file(s) in {wiki_dir}/")

    if not files:
        print("  Warning: No files to index. Add documents to wiki/")
        return

    total_chunks = 0
    start_time = time.time()

    for file_path in files:
        print(f"\n  -> {file_path.name}")
        text = load_document(file_path)
        if not text:
            continue

        # Chunk
        chunks = list(chunk_text(text))
        print(f"    {len(chunks)} chunk(s)")

        # Embed + store in ChromaDB
        ids = []
        documents = []
        metadatas = []
        embeddings = []

        rel_path = str(file_path.relative_to(wiki_dir))

        for i, chunk in enumerate(chunks):
            chunk_id = make_chunk_id(rel_path, i)
            embedding = model.encode(chunk).tolist()

            ids.append(chunk_id)
            documents.append(chunk)
            metadatas.append({
                "source_file": rel_path,
                "source_dir": "wiki",
                "chunk_index": i,
                "file_type": file_path.suffix.lower(),
            })
            embeddings.append(embedding)

        # Upsert (insert or update if already exists)
        if ids:
            collection.upsert(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
                embeddings=embeddings,
            )
            total_chunks += len(ids)

    elapsed = time.time() - start_time
    print(f"\n{'=' * 50}")
    print(f"Indexed {total_chunks} chunks from {len(files)} file(s)")
    print(f"  Duration: {elapsed:.1f}s")
    print(f"  ChromaDB: {CHROMA_DIR}/")
    print(f"{'=' * 50}")


def index_single_file(file_path: Path):
    """Re-index a single file (used by file watcher)."""
    model = get_embedding_model()
    collection = get_chroma_collection()

    text = load_document(file_path)
    if not text:
        return

    chunks = list(chunk_text(text))
    rel_path = str(file_path.relative_to(WIKI_DIR))

    # Delete old chunks for this file
    existing = collection.get(where={"source_file": rel_path})
    if existing["ids"]:
        collection.delete(ids=existing["ids"])

    # Add new chunks
    ids, documents, metadatas, embeddings = [], [], [], []
    for i, chunk in enumerate(chunks):
        chunk_id = make_chunk_id(rel_path, i)
        embedding = model.encode(chunk).tolist()
        ids.append(chunk_id)
        documents.append(chunk)
        metadatas.append({
            "source_file": rel_path,
            "source_dir": "wiki",
            "chunk_index": i,
            "file_type": file_path.suffix.lower(),
        })
        embeddings.append(embedding)

    if ids:
        collection.upsert(
            ids=ids, documents=documents,
            metadatas=metadatas, embeddings=embeddings,
        )
    print(f"  Re-indexed: {rel_path} ({len(ids)} chunks)")


def remove_file_from_index(file_path: Path):
    """Remove a file from the index (when file is deleted)."""
    collection = get_chroma_collection()
    rel_path = str(file_path.relative_to(WIKI_DIR))
    existing = collection.get(where={"source_file": rel_path})
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
        print(f"  Removed from index: {rel_path}")


# ──────────────────────────────────────
# CLI
# ──────────────────────────────────────

if __name__ == "__main__":
    import sys
    force = "--force" in sys.argv
    index_all(force=force)
