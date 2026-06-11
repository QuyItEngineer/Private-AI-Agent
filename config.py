"""
Config — All settings are centralized here.
API key is read from .env file, never hardcoded.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# --- Paths ---
BASE_DIR = Path(__file__).parent
WIKI_DIR = BASE_DIR / "wiki"
CHROMA_DIR = BASE_DIR / "chroma_db"

# --- Gemini API ---
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GEMINI_MODEL = "gemini-2.5-flash"
MAX_TOKENS = 2048

# --- Embedding ---
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# --- Chunking ---
CHUNK_SIZE = 800       # approximate tokens (calculated as chars / 4)
CHUNK_OVERLAP = 100    # overlap between chunks to preserve context

# --- Retrieval ---
TOP_K = 5              # number of chunks returned per search

# --- System Prompt (fixed part, prompt-cached) ---
SYSTEM_PROMPT = """You are an AI assistant that answers questions based on project documents.

Rules:
1. ONLY rely on the provided context. If not found, say so clearly.
2. DO NOT cite source file names in the answer. Sources will be displayed separately on the UI.
3. If there is conflicting information, state both values and note "needs confirmation with the team".
4. Answer in the same language the user asks in (Vietnamese/English).
5. Answer as CONCISELY as possible. Get straight to the point. No lengthy explanations.
"""
