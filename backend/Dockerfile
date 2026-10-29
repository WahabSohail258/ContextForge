# ============================================================
# Backend Dockerfile — Multi-stage build
# Includes: Python 3.11, Tesseract OCR, Poppler (pdf2image)
# ============================================================

# ── Stage 1: Builder ────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy project config and install Python deps into /install
COPY pyproject.toml .
RUN pip install --upgrade pip && \
    pip install --prefix=/install --no-cache-dir \
    fastapi uvicorn[standard] python-multipart sse-starlette email-validator \
    sqlmodel==0.0.31 aiosqlite alembic \
    python-jose[cryptography] passlib[bcrypt] bcrypt \
    langchain langchain-community langchain-ollama langchain-huggingface \
    langgraph \
    qdrant-client langchain-qdrant \
    sentence-transformers \
    pypdf python-docx python-pptx \
    pytesseract Pillow opencv-python-headless pdf2image \
    httpx aiohttp \
    pydantic-settings python-dotenv \
    tiktoken rank-bm25 numpy structlog rich \
    "unstructured[pdf,docx,pptx]"


# ── Stage 2: Runtime ────────────────────────────────────────
FROM python:3.11-slim AS runtime

# Install system runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    # OCR
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-osd \
    # PDF to image conversion
    poppler-utils \
    # LibreOffice for DOCX/PPTX (unstructured needs it)
    libmagic1 \
    # Image processing
    libgl1 \
    libglib2.0-0 \
    # Networking
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed Python packages from builder
COPY --from=builder /install /usr/local

WORKDIR /app

# Copy application source
COPY app/ ./app/

# Create directories
RUN mkdir -p /app/uploads /app/data /app/logs

# Non-root user for security
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
