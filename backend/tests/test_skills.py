"""Workbench integration tests: real auth and SQLite, no external model/server."""
from __future__ import annotations

import io
import json
import re
import zipfile
from copy import deepcopy

import httpx
import pytest
from fastapi import FastAPI

from app.api.v1 import auth, skills
from app.services import skill_service
from app.core import database
from app.core.config import settings


@pytest.fixture
async def client():
    app = FastAPI()
    app.include_router(auth.router, prefix="/v1")
    app.include_router(skills.router, prefix="/v1")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as session:
        yield session


async def register(client, username="owner"):
    response = await client.post("/v1/auth/register", json={
        "username": username, "email": f"{username}@example.com",
        "password": "test-password-123",
    })
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def owner(client):
    return await register(client)


@pytest.fixture
async def demo(client, owner):
    response = await client.post("/v1/skills/demo", headers=owner)
    assert response.status_code in (200, 201), response.text
    return response.json()


async def test_authentication_required(client):
    for method, path in [("GET", "/v1/skills"), ("GET", "/v1/skills/sources"),
                         ("POST", "/v1/skills/demo")]:
        response = await client.request(method, path)
        assert response.status_code == 401


def editable(skill):
    return {key: deepcopy(skill[key]) for key in (
        "name", "description", "instructions", "rules", "scenarios", "gaps", "version"
    )}


async def test_owner_isolation(client, owner, demo):
    other = await register(client, "another")
    skill_id = demo["id"]
    response = await client.get("/v1/skills", headers=other)
    assert response.status_code == 200
    assert skill_id not in response.text
    for suffix in ("", "/versions", "/export"):
        response = await client.get(f"/v1/skills/{skill_id}{suffix}", headers=other)
        assert response.status_code == 404
    response = await client.put(f"/v1/skills/{skill_id}", headers=other, json=editable(demo))
    assert response.status_code == 404
    source = demo["source_snapshots"][0]
    response = await client.put(f"/v1/skills/sources/{source['id']}", headers=other,
                               json={"title": "Tampered", "content": "Alter another user's policy."})
    assert response.status_code == 404
    response = await client.post("/v1/skills", headers=other,
                                json={"workflow": "Copy private source", "source_ids": [source["id"]]})
    assert response.status_code == 404


async def test_edits_use_optimistic_version_and_reject_fabricated_evidence(client, owner, demo):
    path = f"/v1/skills/{demo['id']}"
    body = editable(demo)
    body["name"] = "Updated SSO runbook"
    response = await client.put(path, headers=owner, json=body)
    assert response.status_code == 200, response.text
    assert response.json()["version"] == demo["version"] + 1
    response = await client.put(path, headers=owner, json=body)
    assert response.status_code == 409

    current = (await client.get(path, headers=owner)).json()
    body = editable(current)
    body["rules"][0]["quote"] = "An invented instruction absent from all evidence."
    response = await client.put(path, headers=owner, json=body)
    assert response.status_code == 422
    unchanged = (await client.get(path, headers=owner)).json()
    assert unchanged["version"] == current["version"]
    assert unchanged["rules"] == current["rules"]


async def test_source_drift_blocks_approval_export_and_refresh_preserves_history(client, owner, demo, monkeypatch):
    async def unavailable(*args, **kwargs):
        raise httpx.ConnectError("Offline")
    monkeypatch.setattr(skill_service, "ollama_chat", unavailable)
    path = f"/v1/skills/{demo['id']}"
    approved = await client.post(path + "/approve", headers=owner, json={"version": demo["version"]})
    assert approved.status_code == 200, approved.text
    approved = approved.json()
    assert approved["status"] == "approved"
    source = demo["source_snapshots"][0]
    changed_text = source["content"] + "\nEscalate to the identity team within fifteen minutes."
    response = await client.put(f"/v1/skills/sources/{source['id']}", headers=owner,
                               json={"title": source["title"], "content": changed_text})
    assert response.status_code == 200, response.text
    current = (await client.get(path, headers=owner)).json()
    assert current["drift"]["has_changes"] is True
    change = current["drift"]["changes"][0]
    assert change["before"] == source["content"]
    assert change["after"] == changed_text
    assert change["affected_rule_ids"]
    assert (await client.get(path + "/export", headers=owner)).status_code == 409
    assert (await client.post(path + "/approve", headers=owner,
                             json={"version": current["version"]})).status_code == 409
    refreshed = await client.post(path + "/refresh", headers=owner, json={"version": current["version"]})
    assert refreshed.status_code == 200, refreshed.text
    refreshed = refreshed.json()
    assert refreshed["status"] == "draft"
    assert refreshed["version"] > approved["version"]
    assert refreshed["drift"]["has_changes"] is False
    assert refreshed["source_snapshots"][0]["content"] == changed_text
    assert refreshed["scenarios"] == demo["scenarios"]
    history = await client.get(path + "/versions", headers=owner)
    assert history.status_code == 200
    original = next(item for item in history.json() if item["version"] == demo["version"])
    assert original["instructions"] == demo["instructions"]


async def test_export_is_portable_and_contains_original_evidence(client, owner, demo):
    response = await client.get(f"/v1/skills/{demo['id']}/export", headers=owner)
    assert response.status_code == 200, response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        root = demo["slug"] + "/"
        markdown = archive.read(root + "SKILL.md").decode()
        assert markdown.startswith("---\nname: " + demo["slug"] + "\ndescription: ")
        for reference in re.findall(r"\]\((references/[^)]+)\)", markdown):
            assert root + reference in archive.namelist()
        assert len(re.findall(r"\]\((references/[^)]+)\)", markdown)) == len(demo["source_snapshots"])
        for index, source in enumerate(demo["source_snapshots"], 1):
            assert source["content"] in archive.read(root + f"references/source-{index}.md").decode()
        provenance = json.loads(archive.read(root + "provenance.json"))
        assert provenance["version"] == demo["version"]
        assert provenance["source_snapshots"] == demo["source_snapshots"]
        assert json.loads(archive.read(root + "evals/scenarios.json")) == demo["scenarios"]


async def test_generation_uses_selected_original_sources(client, owner, monkeypatch):
    source = await client.post("/v1/skills/sources", headers=owner, json={
        "title": "Identity policy", "content": "Escalate SSO failures to the identity team."
    })
    assert source.status_code in (200, 201), source.text
    source = source.json()
    calls = []
    async def generate(system, user, json_mode=False):
        calls.append(json.loads(user))
        assert json_mode
        return json.dumps({"description": "Use for SSO failures.",
            "instructions": "Escalate SSO failures to the identity team.", "gaps": [],
            "rules": [{"instruction": "Escalate SSO failures.", "source_id": source["id"],
                       "quote": source["content"]}]})
    monkeypatch.setattr(skill_service, "ollama_chat", generate)
    response = await client.post("/v1/skills", headers=owner,
        json={"workflow": "Resolve SSO failures", "source_ids": [source["id"]]})
    assert response.status_code in (200, 201), response.text
    assert response.json()["generation_mode"] == "ollama"
    assert calls[0]["sources"][0]["content"] == source["content"]


async def test_model_hallucinated_quote_falls_back_to_labeled_original_excerpt(client, owner, monkeypatch):
    source = (await client.post("/v1/skills/sources", headers=owner, json={
        "title": "Policy", "content": "Contact the identity team for SSO failures."
    })).json()
    async def hallucinate(*args, **kwargs):
        return json.dumps({"description": "Use for SSO.", "instructions": "Send a password.",
            "gaps": [], "rules": [{"instruction": "Send a password.", "source_id": source["id"],
                                   "quote": "Send a password."}]})
    monkeypatch.setattr(skill_service, "ollama_chat", hallucinate)
    response = await client.post("/v1/skills", headers=owner,
        json={"workflow": "Resolve SSO failures", "source_ids": [source["id"]]})
    assert response.status_code in (200, 201), response.text
    draft = response.json()
    assert draft["generation_mode"] == "extractive"
    assert draft["gaps"]
    assert "Send a password" not in draft["instructions"]
    assert all(rule["quote"] in source["content"] for rule in draft["rules"])


async def test_runner_compares_actual_outputs_and_records_failures(client, owner, demo, monkeypatch):
    path = f"/v1/skills/{demo['id']}"
    body = editable(demo)
    body["scenarios"] = [{"id": "escalate", "name": "Escalation", "input": "My SSO failed.",
        "expected_output": "Refer to identity team without asking for passwords.",
        "required_phrases": ["identity team"], "forbidden_phrases": ["send your password"]}]
    saved = await client.put(path, headers=owner, json=body)
    assert saved.status_code == 200, saved.text
    version = saved.json()["version"]
    calls = []
    async def respond(system, user, json_mode=False):
        calls.append((system, user))
        return "Contact the IDENTITY TEAM." if "following skill" in system else "Try restarting."
    monkeypatch.setattr(skill_service, "ollama_chat", respond)
    response = await client.post(path + "/test", headers=owner, json={"version": version})
    assert response.status_code == 200, response.text
    run = response.json()
    assert run["passed"] == 1 and run["baseline_passed"] == 0
    assert len(calls) == 2 and calls[0][1] == calls[1][1] == "My SSO failed."
    assert saved.json()["instructions"] in calls[0][0]
    assert saved.json()["instructions"] not in calls[1][0]
    assert run["results"][0]["output"] != run["results"][0]["baseline_output"]
    async def unsafe(*args, **kwargs):
        return "Contact the identity team and send your password."
    monkeypatch.setattr(skill_service, "ollama_chat", unsafe)
    failed = (await client.post(path + "/test", headers=owner, json={"version": version})).json()
    assert failed["passed"] == 0
    assert failed["results"][0]["checks"][1]["passed"] is False
    async def offline(*args, **kwargs):
        raise httpx.ConnectError("No Ollama")
    monkeypatch.setattr(skill_service, "ollama_chat", offline)
    response = await client.post(path + "/test", headers=owner, json={"version": version})
    assert response.status_code == 503
    current = (await client.get(path, headers=owner)).json()
    assert current["latest_run"]["id"] == failed["id"]


async def test_scenarios_cannot_pass_without_criteria(client, owner, demo):
    body = editable(demo)
    body["scenarios"] = [{"id": "empty", "name": "Empty checks", "input": "SSO failed",
        "expected_output": "Resolve the issue", "required_phrases": [], "forbidden_phrases": []}]
    response = await client.put(f"/v1/skills/{demo['id']}", headers=owner, json=body)
    assert response.status_code == 422
    body["scenarios"][0]["required_phrases"] = ["escalate"]
    body["scenarios"][0]["forbidden_phrases"] = ["ESCALATE"]
    response = await client.put(f"/v1/skills/{demo['id']}", headers=owner, json=body)
    assert response.status_code == 422


async def test_demo_is_idempotent_and_upload_preserves_text(client, owner, demo):
    again = await client.post("/v1/skills/demo", headers=owner)
    assert again.json()["id"] == demo["id"]
    sources_before = (await client.get("/v1/skills/sources", headers=owner)).json()
    assert len(sources_before) == len(demo["source_snapshots"])
    text = "Escalate unresolved SSO failures after 15 minutes.\nKeep the exact diagnostic error."
    response = await client.post("/v1/skills/sources/upload", headers=owner,
                                files={"file": ("policy.txt", text.encode(), "text/plain")})
    assert response.status_code == 201, response.text
    assert response.json()["content"] == text
    assert response.json()["title"] == "policy.txt"


async def test_document_import_extracts_original_and_tables_and_checks_owner(client, owner, tmp_path, monkeypatch):
    from app.services.document_service import DocumentService

    owner_id = (await client.get("/v1/auth/me", headers=owner)).json()["id"]
    original = "Escalate unresolved SSO failures after fifteen minutes."
    original_path = tmp_path / "original.txt"
    original_path.write_text(original, encoding="utf-8")
    async with database.AsyncSessionFactory() as session:
        document = database.Document(owner_id=owner_id, filename="original.txt", original_filename="Policy.txt",
            file_type="txt", file_size=len(original), file_path=str(original_path), status="ready",
            summary="LOSSY SUMMARY MUST NOT BECOME SOURCE EVIDENCE")
        session.add(document)
        await session.commit()
        document_id = document.id
    extraction_calls = []
    async def extract(self, path, file_type, doc_id):
        extraction_calls.append(path)
        assert path == str(original_path)
        return {"raw_text": original_path.read_text(encoding="utf-8"),
                "tables": [{"rows": [["Severity", "Response"], ["Critical", "Immediately"]]}]}
    monkeypatch.setattr(DocumentService, "extract", extract)
    response = await client.post("/v1/skills/sources/import", headers=owner, json={"document_ids": [document_id]})
    assert response.status_code == 201, response.text
    source = response.json()[0]
    assert source["document_id"] == document_id
    assert original in source["content"]
    assert "Critical | Immediately" in source["content"]
    assert "LOSSY SUMMARY" not in source["content"]
    other = await register(client, "other_importer")
    response = await client.post("/v1/skills/sources/import", headers=other, json={"document_ids": [document_id]})
    assert response.status_code == 404
    assert len(extraction_calls) == 1
    assert (await client.get("/v1/skills/sources", headers=other)).json() == []


async def test_full_app_studio_upload_processes_and_imports_without_rag(tmp_path, monkeypatch):
    from app.main import app

    monkeypatch.setattr(settings, "ENABLE_RAG", False)
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as full_client:
        headers = await register(full_client, "studio_owner")
        original = "Never request passwords. Escalate SSO failures to the identity team."
        response = await full_client.post("/v1/documents/upload", headers=headers,
            files={"files": ("studio-policy.txt", original.encode(), "text/plain")})
        assert response.status_code == 202, response.text
        assert response.json()["failed"] == []
        document_id = response.json()["uploaded"][0]["id"]
        document = await full_client.get(f"/v1/documents/{document_id}", headers=headers)
        assert document.json()["status"] == "ready", document.text
        assert document.json()["chunk_count"] == 0
        async with database.AsyncSessionFactory() as session:
            stored = await session.get(database.Document, document_id)
            assert json.loads(stored.qdrant_ids) == []
        imported = await full_client.post("/v1/skills/sources/import", headers=headers,
            json={"document_ids": [document_id]})
        assert imported.status_code == 201, imported.text
        assert imported.json()[0]["content"] == original
