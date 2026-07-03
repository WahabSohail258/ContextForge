"""
tests/conftest.py — pytest configuration and shared fixtures.
"""
from __future__ import annotations

import asyncio
import pytest
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlalchemy.orm import sessionmaker


@pytest.fixture(scope="session")
def event_loop():
    """Use a single event loop for the entire test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(autouse=True)
async def reset_db():
    """
    Reset the test database before each test.
    Uses an in-memory SQLite database scoped to each test.
    """
    import app.core.database as db_module

    # Override engine with in-memory SQLite for tests
    test_engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        connect_args={"check_same_thread": False},
    )

    test_session_factory = sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    # Patch the module-level engine and session factory
    original_engine = db_module.engine
    original_factory = db_module.AsyncSessionFactory

    db_module.engine = test_engine
    db_module.AsyncSessionFactory = test_session_factory

    # Create tables
    async with test_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)

    yield

    # Restore originals
    db_module.engine = original_engine
    db_module.AsyncSessionFactory = original_factory

    await test_engine.dispose()
