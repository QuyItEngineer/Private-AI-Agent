# Cung AI Agent

Cung AI Agent - A local AI Agent for searching and answering questions from project documents using Claude API + ChromaDB.

## Architecture

```
User Query
    |
    v
+------------------------------------------+
|              Web UI (Gradio)             |
+-------------------+----------------------+
                    |
                    v
+------------------------------------------+
|              Agent Loop                  |
|  1. Receive query                        |
|  2. Embed query (local)                  |
|  3. Retrieve top-k chunks (ChromaDB)     |
|  4. Send query + context -> Claude API   |
|  5. Return answer + cite sources         |
+-------------------+----------------------+
                    |
           +--------+--------+
           v                 v
+----------------+   +----------------+
|  ChromaDB      |   |  Claude API    |
|  (local)       |   |  (remote)      |
|                |   |                |
|  Vector DB     |   |  Reasoning     |
|  + Metadata    |   |  + Answers     |
+-------+--------+   +----------------+
        |
        v
+------------------------------------------+
|        Indexing Pipeline (local)          |
|                                          |
|  wiki/*.md, *.xlsx, *.docx               |
|       |                                  |
|  Chunking (800 tokens, overlap 100)      |
|       |                                  |
|  Embedding (all-MiniLM-L6-v2, ~80MB)    |
|       |                                  |
|  Store in ChromaDB                       |
|                                          |
|  + File Watcher (watchdog) auto re-index |
+------------------------------------------+
```

## Installation

### 1. Clone & create virtual environment

```bash
cd project
python -m venv .venv
source .venv/bin/activate  # Mac/Linux
# .venv\Scripts\activate   # Windows
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure API key

```bash
cp .env.example .env
# Edit .env file, enter your API key:
# ANTHROPIC_API_KEY=sk-ant-xxxxx
```

### 4. Add documents

Place `.md`, `.xlsx`, `.docx` files into the `wiki/` directory.

### 5. Index documents

```bash
python indexer.py          # First-time indexing
python indexer.py --force  # Re-index from scratch (deletes old data)
```

### 6. Run Web UI

```bash
python server.py
# Open browser: http://localhost:7860
```

## Prompt Caching

Prompt caching reduces API costs when calling Claude multiple times:

```python
# In agent.py — system prompt is marked for caching:
system=[
    {
        "type": "text",
        "text": SYSTEM_PROMPT,
        "cache_control": {"type": "ephemeral"},
    }
]
```

- **First call**: Anthropic caches the system prompt (~200 tokens). Charged at normal rate.
- **Subsequent calls (within ~5 min)**: System prompt is read from cache -> reduces input tokens -> reduces cost.
- **Only the fixed part is cached** (system prompt). The RAG context changes per query, so it is not cached.

## Conflict Handling

The agent automatically detects conflicts when context from multiple files provides different information about the same topic.

Example: `sample-api.md` states rate limit is 100 req/min, `sample-deployment.md` states 200 req/min.
-> Claude will highlight both sources and let the user decide.

## Demo Queries

After indexing sample data, try:

1. **Vietnamese**: "API authentication hoat dong the nao?"
2. **English**: "What is the rate limit for API requests?"
   -> This query will trigger conflict detection between the 2 files.

## Project Structure

```
project/
├── .env.example       # API key template
├── .gitignore
├── requirements.txt
├── config.py          # All settings
├── indexer.py         # Document loading + chunking + embedding + ChromaDB
├── retriever.py       # Query -> vector search -> top-k chunks
├── agent.py           # Agent loop: retrieve + Claude API + prompt caching
├── watcher.py         # File watcher (auto re-index)
├── app.py             # Gradio web UI
├── wiki/              # Documents directory
│   ├── sample-api.md
│   └── sample-deployment.md
└── README.md
```

## RAM Usage (estimated)

| Component       | RAM              |
| --------------- | ---------------- |
| Python runtime  | ~200MB           |
| Embedding model | ~80MB            |
| ChromaDB        | ~200MB           |
| Gradio          | ~100MB           |
| **Total** | **~600MB** |

## Support

If you find this project helpful, consider buying me a coffee!

<p align="center">
  <img src="templates/src/images/QRCode.PNG" alt="Buy me a coffee" width="250"/>
</p>

## License

This project is licensed under the MIT License.

Copyright (c) 2026 quyhbn

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
