"""
Web UI — Modern AI assistant-style RAG Agent interface.

Features:
  - Chat-style Q&A with Gemini
  - Collapsible source verification
  - Token stats + error log
  - Beige theme
"""

import logging
import threading
import traceback

import gradio as gr

# --- Logging setup ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("rag_agent.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("rag-agent")

from agent import ask, AgentResponse
from indexer import index_all
from config import WIKI_DIR, GEMINI_MODEL


# ──────────────────────────────────────
# Custom CSS — Beige AI Agent Theme
# ──────────────────────────────────────

CUSTOM_CSS = """
/* === Base overrides === */
.gradio-container {
    max-width: 820px !important;
    margin: 0 auto !important;
    background: #FAF6F1 !important;
    font-family: 'Inter', 'SF Pro Display', -apple-system, sans-serif !important;
}
.main { background: #FAF6F1 !important; }
footer { display: none !important; }

/* === Header === */
.app-header {
    text-align: center;
    padding: 2.5rem 1rem 1.5rem;
}
.app-header h1 {
    font-size: 1.6rem;
    font-weight: 600;
    color: #3D3529;
    margin: 0 0 0.3rem;
    letter-spacing: -0.02em;
}
.app-header p {
    font-size: 0.85rem;
    color: #8C7E6A;
    margin: 0;
}

/* === Search bar === */
.search-area {
    background: #FFFFFF;
    border: 1px solid #E8E0D4;
    border-radius: 16px;
    padding: 6px;
    margin: 0 0 1.5rem;
    box-shadow: 0 1px 3px rgba(61, 53, 41, 0.04);
    transition: border-color 0.2s, box-shadow 0.2s;
}
.search-area:focus-within {
    border-color: #C4B89C;
    box-shadow: 0 2px 8px rgba(61, 53, 41, 0.08);
}
.search-area .gr-text-input textarea,
.search-area .gr-text-input input {
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
    font-size: 0.95rem !important;
    padding: 10px 14px !important;
    color: #3D3529 !important;
}
.search-area .gr-text-input textarea::placeholder,
.search-area .gr-text-input input::placeholder {
    color: #B5A994 !important;
}
.search-area .gr-text-input { border: none !important; box-shadow: none !important; }

/* === Send button === */
.send-btn {
    background: #3D3529 !important;
    color: #FAF6F1 !important;
    border: none !important;
    border-radius: 12px !important;
    font-size: 0.85rem !important;
    font-weight: 500 !important;
    padding: 10px 24px !important;
    cursor: pointer;
    transition: background 0.2s !important;
    min-width: 72px !important;
}
.send-btn:hover { background: #564D3D !important; }

/* === Answer card === */
.answer-card {
    background: #FFFFFF;
    border: 1px solid #E8E0D4;
    border-radius: 16px;
    padding: 1.5rem;
    margin-bottom: 1rem;
    min-height: 80px;
    box-shadow: 0 1px 3px rgba(61, 53, 41, 0.04);
}
.answer-card .label-text {
    font-size: 0.7rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #8C7E6A;
    margin-bottom: 0.75rem;
    font-weight: 600;
}
.answer-card .prose { color: #3D3529; line-height: 1.7; }

/* === Accordion (sources, stats, errors) === */
.info-accordion {
    background: transparent !important;
    border: none !important;
}
.info-accordion .label-wrap {
    background: #F3EDE4 !important;
    border: 1px solid #E8E0D4 !important;
    border-radius: 12px !important;
    padding: 0.6rem 1rem !important;
    margin-bottom: 0.5rem !important;
}
.info-accordion .label-wrap span {
    font-size: 0.8rem !important;
    font-weight: 500 !important;
    color: #5C5243 !important;
}

/* === Reindex button === */
.reindex-btn {
    background: #F3EDE4 !important;
    color: #5C5243 !important;
    border: 1px solid #E8E0D4 !important;
    border-radius: 10px !important;
    font-size: 0.8rem !important;
    font-weight: 500 !important;
    padding: 8px 16px !important;
    transition: background 0.2s !important;
}
.reindex-btn:hover { background: #E8E0D4 !important; }

/* === Status badge === */
.status-badge {
    font-size: 0.75rem;
    color: #8C7E6A;
    padding: 0.4rem 0;
}

/* === Footer === */
.app-footer {
    text-align: center;
    padding: 1.5rem 0 1rem;
    font-size: 0.72rem;
    color: #B5A994;
}

/* === Misc overrides === */
.gr-box, .gr-panel { border: none !important; background: transparent !important; }
.gr-padded { padding: 0 !important; }
label { display: none !important; }
.gr-text-input textarea, .gr-text-input input { color: #3D3529 !important; }
"""


# ──────────────────────────────────────
# Handlers
# ──────────────────────────────────────

def handle_query(query: str):
    if not query.strip():
        return "Enter a question to get started.", "", "", ""

    try:
        logger.info(f"Query: {query}")
        result: AgentResponse = ask(query)

        # Format sources as compact list
        sources_parts = []
        for i, chunk in enumerate(result.chunks, 1):
            score_pct = int(chunk.similarity * 100)
            sources_parts.append(
                f"**{i}.** `{chunk.source_file}` — "
                f"chunk #{chunk.chunk_index} · "
                f"match {score_pct}%"
            )
        sources_md = "\n\n".join(sources_parts) if sources_parts else "No sources found."

        stats = (
            f"Model: {GEMINI_MODEL}\n"
            f"Input: {result.total_input_tokens} tokens\n"
            f"Output: {result.total_output_tokens} tokens"
        )

        logger.info(f"OK — {result.total_input_tokens} in / {result.total_output_tokens} out")
        return result.answer, sources_md, stats, ""

    except ValueError as e:
        logger.error(f"Config error: {e}")
        return "", "", "", f"Config error: {e}"
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"Unexpected error: {tb}")
        return "", "", "", f"Error: {e}\n\n{tb}"


def handle_reindex():
    try:
        logger.info("Re-indexing all documents...")
        index_all(force=True)
        logger.info("Re-index complete.")
        return "Indexing complete."
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"Index error: {tb}")
        return f"Error: {e}"


# ──────────────────────────────────────
# UI
# ──────────────────────────────────────

def create_app() -> gr.Blocks:

    with gr.Blocks(
        title="RAG Agent",
        css=CUSTOM_CSS,
        theme=gr.themes.Base(),
    ) as app:

        # Header
        gr.HTML(
            '<div class="app-header">'
            '<h1>Cung AI Agent</h1>'
            '<p>Project document Q&A &middot; Gemini + ChromaDB</p>'
            '</div>'
        )

        # Search bar
        with gr.Group(elem_classes=["search-area"]):
            with gr.Row():
                query_input = gr.Textbox(
                    placeholder="Ask something about the documents...",
                    lines=1,
                    show_label=False,
                    container=False,
                    scale=5,
                )
                ask_btn = gr.Button(
                    "Ask",
                    variant="primary",
                    scale=1,
                    min_width=72,
                    elem_classes=["send-btn"],
                )

        # Answer
        with gr.Group(elem_classes=["answer-card"]):
            gr.HTML('<div class="label-text">Answer</div>')
            answer_output = gr.Markdown(elem_classes=["prose"])

        # Collapsible sections
        with gr.Accordion("Source Verification", open=False, elem_classes=["info-accordion"]):
            sources_output = gr.Markdown()

        with gr.Accordion("API Stats", open=False, elem_classes=["info-accordion"]):
            stats_output = gr.Textbox(lines=3, interactive=False, show_label=False)

        with gr.Accordion("Error Log", open=False, elem_classes=["info-accordion"]):
            error_output = gr.Textbox(
                lines=5,
                interactive=False,
                show_label=False,
                placeholder="No errors.",
            )

        # Reindex
        with gr.Row():
            reindex_btn = gr.Button(
                "Re-index Documents",
                elem_classes=["reindex-btn"],
                size="sm",
            )
            reindex_status = gr.Textbox(
                interactive=False,
                show_label=False,
                container=False,
                elem_classes=["status-badge"],
                scale=3,
            )

        # Footer
        gr.HTML(
            f'<div class="app-footer">'
            f'wiki/ &middot; {GEMINI_MODEL} &middot; local embedding'
            f'</div>'
        )

        # Events
        outputs = [answer_output, sources_output, stats_output, error_output]
        ask_btn.click(fn=handle_query, inputs=[query_input], outputs=outputs)
        query_input.submit(fn=handle_query, inputs=[query_input], outputs=outputs)
        reindex_btn.click(fn=handle_reindex, outputs=[reindex_status])

    return app


# ──────────────────────────────────────
# Main
# ──────────────────────────────────────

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

    app = create_app()
    try:
        app.launch(
            server_name="0.0.0.0",
            server_port=7860,
            share=False,
        )
    finally:
        observer.stop()
        observer.join()
