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

    embed_svc = None
    app.state.rag_enabled = settings.ENABLE_RAG
    if settings.ENABLE_RAG:
        from app.services.embedding_service import EmbeddingService
        from app.services.qdrant_service import QdrantService

        qdrant_svc = QdrantService()
        await qdrant_svc.initialize_collections()
        app.state.qdrant_service = qdrant_svc
        embed_svc = EmbeddingService()
        await embed_svc.initialize()
        app.state.embedding_service = embed_svc
        logger.info("RAG services initialized", model=settings.EMBED_MODEL)

    logger.info("🚀 Backend ready — all services initialized")
    yield

    # Shutdown
    logger.info("Shutting down backend…")
    if embed_svc is not None:
        await embed_svc.shutdown()


# ── FastAPI Application ────────────────────────────────────────────────────────
app = FastAPI(
    title="ContextForge Skill Studio",
    description=(
        "Build, review, test, and export agent skills grounded in your team's procedures. "
        "Includes optional multimodal document chat and semantic search."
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
    route = request.url.path.removeprefix("/api").removeprefix("/v1")
    needs_rag = route.startswith("/search/") or (
        request.method == "POST" and route in ("/chat/", "/chat/stream")
    )
    if needs_rag and not settings.ENABLE_RAG:
        return JSONResponse(status_code=503, content={
            "detail": "Document chat and search require ENABLE_RAG=true and a running Qdrant server. The skill studio is available without them."
        })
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
    return {"status": "ok", "service": "contextforge", "rag_enabled": settings.ENABLE_RAG}


@app.get("/ready", tags=["System"])
async def readiness_check(request: Request):
    """Readiness probe — checks all downstream dependencies."""
    checks: dict[str, str] = {"skill_studio": "ok"}

    if not settings.ENABLE_RAG:
        return {"status": "ready", "checks": checks, "rag_enabled": False}

    # Qdrant
    try:
        qdrant = request.app.state.qdrant_service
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
