# Agentic Multimodal RAG Research Assistant

A production-ready, full-stack AI research assistant with an 8-agent LangGraph pipeline,
multimodal document understanding, context compression, and streaming responses.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Next.js 14 Frontend                         │
│  Chat UI · Document Manager · Semantic Search · Analytics Dashboard │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ REST + SSE
┌──────────────────────────────▼──────────────────────────────────────┐
│                         FastAPI Backend                             │
│  Auth · Documents · Chat · Search · Analytics  (JWT, SQLite)       │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────────────┐
│                    LangGraph Multi-Agent Pipeline                   │
│                                                                     │
│  INGESTION:                                                         │
│  Orchestrator → DocumentProcessor → ImageUnderstanding →           │
│  ContextCompression → EmbeddingAgent                               │
│                                                                     │
│  QUERY:                                                             │
│  Orchestrator → RetrievalAgent → ReasoningAgent → CriticAgent      │
└───────────────┬───────────────────────────────────────┬────────────┘
                │                                       │
    ┌───────────▼──────┐                    ┌──────────▼──────────┐
    │  Qdrant Vector DB │                    │  Ollama LLM Server  │
    │  (embeddings)     │                    │  llama3.2 + llava  │
    └──────────────────┘                    └────────────────────┘
```

## Quick Start (Docker)

```bash
# 1. Clone and configure
cp .env.example .env
# Edit .env if needed

# 2. Start all services
docker compose up -d

# 3. Wait for models to download (~2-5 min on first run)
docker logs -f rag_ollama_pull

# 4. Open the app
open http://localhost:3000
```

## Local Development Setup

### Prerequisites
- Python 3.11+
- Node.js 20+
- Ollama (https://ollama.ai)
- Qdrant (via Docker or local binary)
- Tesseract OCR (for scanned documents)

### Backend Setup

```bash
cd backend

# Install Python dependencies
pip install -e ".[dev]"

# Start Qdrant
docker run -d -p 6333:6333 -p 6334:6334 qdrant/qdrant:v1.9.0

# Start Ollama and pull models
ollama serve &
ollama pull llama3.2
ollama pull llava

# Copy and edit environment
cp ../.env.example .env

# Run the backend
python run.py
# → http://localhost:8000
# → http://localhost:8000/docs (Swagger UI)
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
# → http://localhost:3000
```

## Multi-Agent Pipeline

| Agent | Role |
|-------|------|
| **Orchestrator** | Entry point; validates input and routes to the correct pipeline |
| **Document Processor** | Extracts text, tables, images from PDF/DOCX/PPTX/TXT |
| **Image Understanding** | OCR (Tesseract) + captioning (LLaVA) for embedded images |
| **Context Compression** | Summarizes chunks, extracts keywords, reduces token count by ~60% |
| **Embedding Agent** | Sentence Transformer encoding + Qdrant upsert |
| **Retrieval Agent** | Hybrid dense+BM25 search with Reciprocal Rank Fusion |
| **Reasoning Agent** | Chain-of-thought LLM reasoning over compressed context |
| **Critic Agent** | Confidence scoring, hallucination flagging, answer approval |

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/v1/auth/register` | Register new user |
| POST | `/v1/auth/login` | Login and get tokens |
| POST | `/v1/auth/refresh` | Refresh access token |
| GET | `/v1/auth/me` | Get current user profile |
| POST | `/v1/documents/upload` | Upload documents (async processing) |
| GET | `/v1/documents` | List user documents |
| DELETE | `/v1/documents/{id}` | Delete document + embeddings |
| POST | `/v1/chat/stream` | Streaming SSE chat |
| POST | `/v1/chat/` | Non-streaming chat |
| GET | `/v1/chat/conversations` | List conversations |
| POST | `/v1/search/hybrid` | Hybrid dense+BM25 search |
| POST | `/v1/search/semantic` | Dense vector search |
| GET | `/v1/analytics/dashboard` | Analytics metrics |

Full Swagger docs at: `http://localhost:8000/docs`

## Environment Variables

See [.env.example](.env.example) for all configuration options.

Key settings:

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_MODEL` | `llama3.2` | Text generation model |
| `OLLAMA_VISION_MODEL` | `llava` | Vision/captioning model |
| `EMBED_MODEL` | `all-MiniLM-L6-v2` | Sentence transformer model |
| `QDRANT_HOST` | `localhost` | Qdrant server host |
| `MAX_CONTEXT_TOKENS` | `4096` | Max tokens in LLM context |
| `COMPRESSION_SUMMARY_RATIO` | `0.3` | Target compression (30% of original) |
| `TOP_K_RETRIEVE` | `6` | Chunks to retrieve per query |
| `ENABLE_VLLM` | `false` | Use vLLM instead of Ollama |

## Running Tests

```bash
cd backend
pytest tests/ -v

# Run specific test files
pytest tests/test_agents.py -v
pytest tests/test_api.py -v
```

## Docker Services

| Service | Port | Description |
|---------|------|-------------|
| `frontend` | 3000 | Next.js app |
| `backend` | 8000 | FastAPI + LangGraph |
| `qdrant` | 6333 | Vector database |
| `ollama` | 11434 | LLM server |
| `nginx` | 80 | Reverse proxy |

## Project Structure

```
rag_assistant/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app
│   │   ├── core/                # Config, DB, Security
│   │   ├── api/v1/              # Endpoints
│   │   ├── agents/              # LangGraph agents
│   │   ├── services/            # Business logic
│   │   └── rag/                 # Retrieval pipeline
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── app/                 # Next.js App Router pages
│   │   ├── components/          # React components
│   │   └── lib/                 # API client, stores, hooks
│   ├── Dockerfile
│   └── package.json
├── nginx/nginx.conf
├── docker-compose.yml
└── .env.example
```

## Troubleshooting

**Ollama model not found**: Run `ollama pull llama3.2 && ollama pull llava`

**Qdrant connection error**: Ensure Qdrant is running on port 6333

**OCR not working**: Install Tesseract: `apt install tesseract-ocr` (Linux) or `brew install tesseract` (macOS)

**Slow embedding**: Set `EMBED_DEVICE=cuda` if you have a GPU, or use `EMBED_MODEL=paraphrase-MiniLM-L3-v2` for speed

**vLLM mode**: Set `ENABLE_VLLM=true` and configure `VLLM_BASE_URL` and `VLLM_MODEL`
