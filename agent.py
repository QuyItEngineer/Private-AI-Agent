"""
Agent — Core logic: receive query -> retrieve context -> call Gemini API -> return answer.

Features:
  - Conflict detection: if context comes from multiple files, Gemini compares and highlights conflicts.
  - Source citation: each answer includes source files.
  - Context caching: Gemini supports 1M token context window, optimized for RAG.
"""

from dataclasses import dataclass
from typing import Optional

from google import genai
from google.genai import types

from config import GOOGLE_API_KEY, GEMINI_MODEL, MAX_TOKENS, SYSTEM_PROMPT
from retriever import retrieve, format_context, get_unique_sources, RetrievedChunk


@dataclass
class AgentResponse:
    """Response returned from the agent."""
    answer: str
    sources: list
    chunks: list
    total_input_tokens: int
    total_output_tokens: int


def _build_user_message(query: str, context: str) -> str:
    """Build user message with RAG context."""
    return (
        f"## Context from documents:\n\n{context}\n\n"
        f"---\n\n"
        f"## Question:\n{query}"
    )


# Create client once, reuse for all requests
_client: Optional[genai.Client] = None


def _get_client() -> genai.Client:
    """Lazy-init Gemini client."""
    global _client
    if _client is None:
        if not GOOGLE_API_KEY:
            raise ValueError(
                "GOOGLE_API_KEY is not configured. "
                "Create a .env file with: GOOGLE_API_KEY=your-api-key\n"
                "Get a free key at: https://aistudio.google.com/apikey"
            )
        _client = genai.Client(api_key=GOOGLE_API_KEY)
    return _client


def ask(query: str, top_k: int = 5) -> AgentResponse:
    """
    Ask the agent a question.

    Flow:
      1. Retrieve top-k related chunks from ChromaDB
      2. Format context
      3. Call Gemini API
      4. Parse response + metadata

    Args:
        query: user's question
        top_k: number of chunks to retrieve

    Returns:
        AgentResponse containing answer, sources, and usage stats
    """
    client = _get_client()

    # 1. Retrieve
    chunks = retrieve(query, top_k=top_k)
    context = format_context(chunks)
    sources = get_unique_sources(chunks)

    # 2. Call Gemini API
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=_build_user_message(query, context),
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            max_output_tokens=MAX_TOKENS,
            temperature=0.3,  # Keep output stable for RAG
        ),
    )

    # 3. Parse response
    answer = response.text or "Unable to generate an answer."

    # Usage stats
    usage = response.usage_metadata
    total_input = usage.prompt_token_count if usage else 0
    total_output = usage.candidates_token_count if usage else 0

    return AgentResponse(
        answer=answer,
        sources=sources,
        chunks=chunks,
        total_input_tokens=total_input,
        total_output_tokens=total_output,
    )


# ──────────────────────────────────────
# CLI test
# ──────────────────────────────────────

if __name__ == "__main__":
    print("Cung AI Agent — CLI Mode (Gemini)")
    print("Type 'quit' to exit.\n")

    while True:
        query = input("Question: ").strip()
        if query.lower() in ("quit", "exit", "q"):
            break
        if not query:
            continue

        try:
            result = ask(query)
            print(f"\n{result.answer}")
            print(f"\nSources: {', '.join(result.sources)}")
            print(f"Tokens — input: {result.total_input_tokens}, "
                  f"output: {result.total_output_tokens}")
            print("-" * 40)
        except Exception as e:
            print(f"Error: {e}")
