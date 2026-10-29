"""
core/config.py — Centralized settings via Pydantic BaseSettings.

All values can be overridden through environment variables or a .env file.
"""
from __future__ import annotations

import os
from typing import Any, List

from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ─────────────────────────────────────────
    APP_ENV: str = "development"
    APP_SECRET_KEY: str = "change-me-in-production"
    APP_DEBUG: bool = False
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    # The skill studio works without a vector database or embedding downloads.
    # Enable the original document-chat/search pipeline when Qdrant is available.
    ENABLE_RAG: bool = False

    # ── JWT ──────────────────────────────────────────────────
    JWT_SECRET_KEY: str = "change-me-jwt-secret"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── Database ─────────────────────────────────────────────
    DATABASE_URL: str = "sqlite+aiosqlite:///./rag_assistant.db"

    # ── Qdrant ───────────────────────────────────────────────
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_GRPC_PORT: int = 6334
    QDRANT_API_KEY: str = ""
    QDRANT_COLLECTION_DOCUMENTS: str = "rag_documents"
    QDRANT_COLLECTION_IMAGES: str = "rag_images"

    # ── Ollama ────────────────────────────────────────────────
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"
    OLLAMA_VISION_MODEL: str = "llava"
    OLLAMA_TIMEOUT: int = 120

    # ── vLLM (optional) ──────────────────────────────────────
    ENABLE_VLLM: bool = False
    VLLM_BASE_URL: str = "http://localhost:8001"
    VLLM_MODEL: str = "meta-llama/Llama-3.2-3B-Instruct"
    VLLM_API_KEY: str = ""

    # ── Embeddings ───────────────────────────────────────────
    EMBED_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBED_DEVICE: str = "cpu"
    EMBED_BATCH_SIZE: int = 32
    EMBED_DIMENSION: int = 384  # dimension for all-MiniLM-L6-v2

    # ── Document Processing ──────────────────────────────────
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 50
    SUPPORTED_EXTENSIONS: str = "pdf,docx,pptx,txt,png,jpg,jpeg,gif,bmp,tiff"

    # ── OCR ──────────────────────────────────────────────────
    TESSERACT_CMD: str = "/usr/bin/tesseract"
    OCR_LANGUAGE: str = "eng"
    OCR_DPI: int = 300

    # ── Context Compression ──────────────────────────────────
    MAX_CONTEXT_TOKENS: int = 4096
    COMPRESSION_SUMMARY_RATIO: float = 0.3
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 64
    TOP_K_RETRIEVE: int = 6

    # ── CORS ─────────────────────────────────────────────────
    CORS_ORIGINS: Any = ["http://localhost:3000", "http://localhost:8000"]

    # ── Logging ──────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    # ── Derived properties ────────────────────────────────────
    @property
    def supported_extensions_list(self) -> List[str]:
        return [ext.strip().lower() for ext in self.SUPPORTED_EXTENSIONS.split(",")]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def active_llm_url(self) -> str:
        """Returns the active LLM backend URL (vLLM or Ollama)."""
        return self.VLLM_BASE_URL if self.ENABLE_VLLM else self.OLLAMA_BASE_URL

    @property
    def active_model(self) -> str:
        return self.VLLM_MODEL if self.ENABLE_VLLM else self.OLLAMA_MODEL

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v


settings = Settings()
