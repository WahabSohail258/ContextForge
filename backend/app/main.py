"""
app/main.py — FastAPI application entry point.

Configures:
  - CORS middleware
  - Application lifespan (startup/shutdown hooks)
  - API router mounting
  - Health check endpoint
  - Global exception handlers
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.database import init_db
from app.core.logging import setup_logging
from app.api.v1.router import api_router
from app.services.embedding_service import EmbeddingService
from app.services.qdrant_service import QdrantService

# ── Logging ──────────────────────────────────────────────────────────────────
setup_logging()
logger = structlog.get_logger(__name__)


# ── Lifespan (startup / shutdown) ─────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage application lifecycle — init resources on startup, release on shutdown."""
    logger.info("Starting RAG Research Assistant backend…")

    # 1. Initialize database tables
    await init_db()
    logger.info("Database initialized")

    # 2. Warm up embedding model (loads weights into memory once)
    embed_svc = EmbeddingService()
    await embed_svc.initialize()
    app.state.embedding_service = embed_svc
    logger.info("Embedding model loaded", model=settings.EMBED_MODEL)

    # 3. Initialize Qdrant collections
    qdrant_svc = QdrantService()
    await qdrant_svc.initialize_collections()
    app.state.qdrant_service = qdrant_svc
    logger.info(
        "Qdrant collections ready",
        docs=settings.QDRANT_COLLECTION_DOCUMENTS,
        images=settings.QDRANT_COLLECTION_IMAGES,
    )

    logger.info("🚀 Backend ready — all services initialized")
    yield

    # Shutdown
    logger.info("Shutting down backend…")
    await embed_svc.shutdown()


# ── FastAPI Application ────────────────────────────────────────────────────────
app = FastAPI(
    title="Agentic Multimodal RAG Research Assistant",
    description=(
        "Production-ready RAG system with a multi-agent LangGraph pipeline, "
        "multimodal document understanding, context compression, and streaming responses."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)


# ── CORS Middleware ───────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Process-Time"],
)


# ── Request timing middleware ─────────────────────────────────────────────────
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    import time
    start = time.perf_counter()
    response = await call_next(request)
    process_time = time.perf_counter() - start
    response.headers["X-Process-Time"] = f"{process_time:.4f}s"
    return response


# ── Global exception handlers ─────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception", path=request.url.path, error=str(exc))
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Please try again later."},
    )


# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/health", tags=["System"])
async def health_check():
    """Liveness probe — returns 200 if the server is up."""
    return {"status": "ok", "service": "rag-assistant-backend"}


@app.get("/ready", tags=["System"])
async def readiness_check(request: Request):
    """Readiness probe — checks all downstream dependencies."""
    checks: dict[str, str] = {}

    # Qdrant
    try:
        qdrant: QdrantService = request.app.state.qdrant_service
        await qdrant.health_check()
        checks["qdrant"] = "ok"
    except Exception as e:
        checks["qdrant"] = f"error: {e}"

    all_ok = all(v == "ok" for v in checks.values())
    return JSONResponse(
        status_code=200 if all_ok else 503,
        content={"status": "ready" if all_ok else "degraded", "checks": checks},
    )


# ── Mount API router ──────────────────────────────────────────────────────────
app.include_router(api_router, prefix="/v1")
app.include_router(api_router, prefix="/api/v1")
