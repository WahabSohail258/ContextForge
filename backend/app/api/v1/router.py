"""
api/v1/router.py — Aggregates all v1 API routers.
"""
from fastapi import APIRouter

from app.api.v1 import auth, chat, documents, search, analytics, skills

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(chat.router)
api_router.include_router(documents.router)
api_router.include_router(search.router)
api_router.include_router(analytics.router)
api_router.include_router(skills.router)
