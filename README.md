# Cung AI Agent

Cung AI Agent - AI Agent chạy local, tìm kiếm và hỏi đáp từ tài liệu dự án bằng Claude API + ChromaDB.

## Kiến trúc

```
User Query
    │
    ▼
┌─────────────────────────────────────────┐
│              Web UI (Gradio)            │
└──────────────────┬──────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────┐
│              Agent Loop                 │
│  1. Nhận query                          │
│  2. Embed query (local)                 │
│  3. Retrieve top-k chunks (ChromaDB)    │
│  4. Gửi query + context → Claude API   │
│  5. Trả lời + trích dẫn nguồn          │
└──────────────────┬──────────────────────┘
                   │
          ┌────────┴────────┐
          ▼                 ▼
┌──────────────┐   ┌──────────────┐
│  ChromaDB    │   │  Claude API  │
│  (local)     │   │  (remote)    │
│              │   │              │
│  Vector DB   │   │  Reasoning   │
│  + Metadata  │   │  + Answers   │
└──────┬───────┘   └──────────────┘
       │
       ▼
┌──────────────────────────────────────────┐
│           Indexing Pipeline (local)       │
│                                          │
│  wiki/*.md, *.xlsx, *.docx               │
│       ↓                                  │
│  Chunking (800 tokens, overlap 100)      │
│       ↓                                  │
│  Embedding (all-MiniLM-L6-v2, ~80MB)    │
│       ↓                                  │
│  Lưu ChromaDB                            │
│                                          │
│  + File Watcher (watchdog) auto re-index │
└──────────────────────────────────────────┘
```

## Cài đặt

### 1. Clone & tạo virtual environment

```bash
cd project
python -m venv .venv
source .venv/bin/activate  # Mac/Linux
# .venv\Scripts\activate   # Windows
```

### 2. Cài dependencies

```bash
pip install -r requirements.txt
```

### 3. Cấu hình API key

```bash
cp .env.example .env
# Sửa file .env, điền API key:
# ANTHROPIC_API_KEY=sk-ant-xxxxx
```

### 4. Thêm tài liệu

Đặt file `.md`, `.xlsx`, `.docx` vào thư mục `wiki/`.

### 5. Index tài liệu

```bash
python indexer.py          # Index lần đầu
python indexer.py --force  # Index lại từ đầu (xóa data cũ)
```

### 6. Chạy Web UI

```bash
python server.py
# Mở browser: http://localhost:7860
```

## Cơ chế Prompt Caching

Prompt caching giúp giảm cost API khi gọi Claude nhiều lần:

```python
# Trong agent.py — system prompt được đánh dấu cache:
system=[
    {
        "type": "text",
        "text": SYSTEM_PROMPT,
        "cache_control": {"type": "ephemeral"},
    }
]
```

- **Lần gọi đầu**: Anthropic cache system prompt (~200 tokens). Tính phí bình thường.
- **Các lần sau (trong ~5 phút)**: system prompt được đọc từ cache → giảm input tokens → giảm cost.
- **Chỉ cache phần cố định** (system prompt). Phần context từ RAG thay đổi mỗi query nên không cache.

## Xử lý Conflict

Agent tự phát hiện conflict khi context đến từ nhiều file nói khác nhau về cùng một chủ đề.

Ví dụ: `sample-api.md` ghi rate limit 100 req/phút, `sample-deployment.md` ghi 200 req/phút.
→ Claude sẽ chỉ ra cả hai nguồn và để người dùng quyết định.

## Demo Queries

Sau khi index sample data, thử:

1. **Tiếng Việt**: "API authentication hoạt động thế nào?"
2. **Tiếng Anh**: "What is the rate limit for API requests?"
   → Query này sẽ trigger conflict detection giữa 2 file.

## Cấu trúc Project

```
project/
├── .env.example       # Template cho API key
├── .gitignore
├── requirements.txt
├── config.py          # Tất cả settings
├── indexer.py         # Document loading + chunking + embedding + ChromaDB
├── retriever.py       # Query → vector search → top-k chunks
├── agent.py           # Agent loop: retrieve + Claude API + prompt caching
├── watcher.py         # File watcher (auto re-index)
├── app.py             # Gradio web UI
├── wiki/              # Thư mục tài liệu
│   ├── sample-api.md
│   └── sample-deployment.md
└── README.md
```

## RAM Usage (ước tính)

| Thành phần         | RAM     |
|---------------------|---------|
| Python runtime      | ~200MB  |
| Embedding model     | ~80MB   |
| ChromaDB            | ~200MB  |
| Gradio              | ~100MB  |
| **Tổng**            | **~600MB** |


