"""
tests/test_api.py — FastAPI endpoint tests using httpx.AsyncClient.
"""
from __future__ import annotations

import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
async def client():
    """Async test client against the FastAPI app."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as c:
        yield c


@pytest.fixture
async def registered_user(client: AsyncClient):
    """Register a test user and return tokens."""
    resp = await client.post("/v1/auth/register", json={
        "email": "test@example.com",
        "username": "testuser",
        "password": "testpassword123",
        "full_name": "Test User",
    })
    assert resp.status_code == 201
    return resp.json()


@pytest.fixture
def auth_headers(registered_user: dict):
    return {"Authorization": f"Bearer {registered_user['access_token']}"}


# ── Health endpoints ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"


# ── Auth endpoints ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_register_success(client: AsyncClient):
    resp = await client.post("/v1/auth/register", json={
        "email": "newuser@example.com",
        "username": "newuser",
        "password": "password123",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient, registered_user: dict):
    resp = await client.post("/v1/auth/register", json={
        "email": "test@example.com",
        "username": "differentuser",
        "password": "password123",
    })
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, registered_user: dict):
    resp = await client.post("/v1/auth/login", json={
        "email": "test@example.com",
        "password": "testpassword123",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, registered_user: dict):
    resp = await client.post("/v1/auth/login", json={
        "email": "test@example.com",
        "password": "wrongpassword",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_me(client: AsyncClient, auth_headers: dict):
    resp = await client.get("/v1/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "test@example.com"
    assert data["username"] == "testuser"


@pytest.mark.asyncio
async def test_get_me_unauthenticated(client: AsyncClient):
    resp = await client.get("/v1/auth/me")
    assert resp.status_code == 401


# ── Documents endpoints ────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_documents_empty(client: AsyncClient, auth_headers: dict):
    resp = await client.get("/v1/documents", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_list_documents_unauthenticated(client: AsyncClient):
    resp = await client.get("/v1/documents")
    assert resp.status_code == 401


# ── Chat endpoints ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_conversations_empty(client: AsyncClient, auth_headers: dict):
    resp = await client.get("/v1/chat/conversations", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_create_conversation(client: AsyncClient, auth_headers: dict):
    resp = await client.post("/v1/chat/conversations", headers=auth_headers)
    assert resp.status_code == 201
    data = resp.json()
    assert "id" in data
    assert data["title"] == "New Conversation"
    assert data["message_count"] == 0


@pytest.mark.asyncio
async def test_delete_conversation(client: AsyncClient, auth_headers: dict):
    # Create
    create_resp = await client.post("/v1/chat/conversations", headers=auth_headers)
    conv_id = create_resp.json()["id"]

    # Delete
    del_resp = await client.delete(f"/v1/chat/conversations/{conv_id}", headers=auth_headers)
    assert del_resp.status_code == 204

    # Verify gone
    get_resp = await client.get(f"/v1/chat/conversations/{conv_id}", headers=auth_headers)
    assert get_resp.status_code == 404
