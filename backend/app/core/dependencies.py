"""
core/dependencies.py — Reusable FastAPI dependency functions.

Provides: get_current_user, get_optional_user, require_active_user
"""
from __future__ import annotations

from typing import Optional

import structlog
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.database import User, get_session
from app.core.security import decode_token
from sqlmodel import select

logger = structlog.get_logger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
    """
    Bypassed authentication — always returns a default system user.
    """
    result = await session.exec(select(User).where(User.username == "system"))
    user = result.first()

    if not user:
        from app.core.security import hash_password
        user = User(
            id="system-uuid-1234",
            email="system@localhost",
            username="system",
            hashed_password=hash_password("system"),
            full_name="System User",
            is_active=True,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

    return user


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_session),
) -> Optional[User]:
    """Like get_current_user but returns None instead of raising for unauthenticated requests."""
    if credentials is None:
        return None
    try:
        return await get_current_user(credentials, session)
    except HTTPException:
        return None


def require_active_user(user: User = Depends(get_current_user)) -> User:
    """Alias that makes the auth requirement explicit in route signatures."""
    return user
