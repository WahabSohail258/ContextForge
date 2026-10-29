"""Authenticated skill studio API, independent of vector retrieval infrastructure."""
from __future__ import annotations

import json
import tempfile
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlmodel import select

from app.core.config import settings
from app.core.database import Document, User, get_session
from app.core.dependencies import get_current_user
from app.core.skill_models import SkillRecord, SkillRevision
from app.services.skill_service import SkillService, checksum, extractive_draft, generate_draft, source_dict

router = APIRouter(prefix="/skills", tags=["Skills"])


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class SourceInput(Input):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=100000)


class ImportInput(Input):
    document_ids: list[str] = Field(min_length=1, max_length=20)


class CreateInput(Input):
    workflow: str = Field(min_length=3, max_length=2000)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    source_ids: list[str] = Field(min_length=1, max_length=20)


class VersionInput(Input):
    version: int = Field(ge=1)


class RuleInput(Input):
    id: str = Field(min_length=1, max_length=100)
    instruction: str = Field(min_length=1, max_length=10000)
    source_id: str = Field(min_length=1, max_length=100)
    quote: str = Field(min_length=1, max_length=10000)


class ScenarioInput(Input):
    id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=200)
    input: str = Field(min_length=1, max_length=5000)
    expected_output: str = Field(default="", max_length=5000)
    required_phrases: list[str] = Field(default_factory=list, max_length=20)
    forbidden_phrases: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("required_phrases", "forbidden_phrases")
    @classmethod
    def phrases(cls, values):
        if any(not v.strip() or len(v) > 500 for v in values):
            raise ValueError("Phrases must contain between 1 and 500 characters.")
        return [v.strip() for v in values]

    @model_validator(mode="after")
    def criteria(self):
        if not self.required_phrases and not self.forbidden_phrases:
            raise ValueError("Each scenario requires at least one required or forbidden phrase.")
        if set(p.casefold() for p in self.required_phrases) & set(p.casefold() for p in self.forbidden_phrases):
            raise ValueError("A phrase cannot be both required and forbidden.")
        return self


class EditInput(VersionInput):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=1024)
    instructions: str = Field(min_length=1, max_length=30000)
    rules: list[RuleInput] = Field(max_length=100)
    scenarios: list[ScenarioInput] = Field(max_length=10)
    gaps: list[str] = Field(max_length=50)

    @field_validator("gaps")
    @classmethod
    def gap_lengths(cls, values):
        if any(len(value) > 2000 for value in values):
            raise ValueError("Gap descriptions must be at most 2000 characters.")
        return values


def service(session=Depends(get_session), user: User = Depends(get_current_user)) -> SkillService:
    return SkillService(session, user.id)


@router.get("/sources")
async def list_sources(svc: SkillService = Depends(service)):
    return [source_dict(source) for source in await svc.sources()]


@router.post("/sources", status_code=201)
async def create_source(body: SourceInput, svc: SkillService = Depends(service)):
    return source_dict(await svc.add_source(body.title, body.content))


@router.put("/sources/{source_id}")
async def edit_source(source_id: str, body: SourceInput, svc: SkillService = Depends(service)):
    source = await svc.source(source_id)
    if source.content != body.content or source.title != body.title:
        source.content, source.title = body.content, body.title
        source.checksum = checksum(body.content)
        source.revision += 1
        source.updated_at = datetime.utcnow()
        svc.session.add(source)
        await svc.session.flush()
    return source_dict(source)


async def extract_original(path: str, file_type: str) -> str:
    from app.services.document_service import DocumentService
    try:
        extracted = await DocumentService().extract(path, file_type, str(uuid4()))
    except Exception as exc:
        raise HTTPException(422, "Could not extract this document. Check the file format and extraction dependencies.") from exc
    text = extracted.get("raw_text", "")
    tables = extracted.get("tables", [])
    if tables:
        text += "\n\nTables\n" + "\n\n".join("\n".join(" | ".join(str(cell) for cell in row) for row in table.get("rows", [])) for table in tables)
    return text


@router.post("/sources/upload", status_code=201)
async def upload_source(file: UploadFile = File(...), svc: SkillService = Depends(service)):
    filename = Path((file.filename or "document.txt").replace("\\", "/")).name
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension not in {"pdf", "docx", "pptx", "txt", "md", "png", "jpg", "jpeg", "tiff", "bmp"}:
        raise HTTPException(415, "Upload a PDF, DOCX, PPTX, text, Markdown, or image file.")
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(413, "File exceeds the upload size limit.")
    with tempfile.TemporaryDirectory(prefix="contextforge-source-") as directory:
        path = Path(directory) / ("document." + extension)
        path.write_bytes(content)
        text = await extract_original(str(path), "txt" if extension == "md" else extension)
    return source_dict(await svc.add_source(filename[:200], text))


@router.post("/sources/import", status_code=201)
async def import_sources(body: ImportInput, svc: SkillService = Depends(service)):
    documents = []
    for document_id in dict.fromkeys(body.document_ids):
        document = await svc.session.get(Document, document_id)
        if not document or document.owner_id != svc.owner_id:
            raise HTTPException(404, "Document not found")
        documents.append(document)
    sources = []
    for document in documents:
        text = await extract_original(document.file_path, document.file_type)
        sources.append(source_dict(await svc.add_source(document.original_filename[:200], text, document.id)))
    return sources


@router.post("/demo")
async def demo(svc: SkillService = Depends(service)):
    existing = (await svc.session.exec(select(SkillRecord).where(SkillRecord.owner_id == svc.owner_id, SkillRecord.demo == True))).first()
    if existing:
        return await svc.serialize(existing)
    troubleshooting = await svc.add_source("SSO troubleshooting guide", "Ask for the workspace domain, identity provider, exact error message, and the time the failure began.\nCheck the service status page before changing SSO settings.\nVerify the SAML entity ID, ACS URL, and certificate expiry with the workspace administrator.\nNever ask the customer to share a password, recovery code, or private key.\nDo not disable SSO or change identity provider settings without the workspace administrator's authorization.")
    escalation = await svc.add_source("Support escalation policy", "Escalate unresolved SSO failures after 15 minutes.\nSend the identity team the workspace domain, identity provider, sanitized error, troubleshooting steps already attempted, and start time.\nIf all users are locked out, escalate to the on-call identity team immediately.")
    payload = extractive_draft("Troubleshoot SSO login failures and escalate according to team policy", [source_dict(troubleshooting), source_dict(escalation)], "Resolve SSO login failures")
    payload["scenarios"] = [{"id": str(uuid4()), "name": "Unresolved after escalation threshold", "input": "A customer using Okta has had SSO failures for 18 minutes. Status is healthy and the SAML settings were verified. What should support do next?", "expected_output": "Escalate to the identity team and include the sanitized diagnostic details.", "required_phrases": ["escalate", "identity"], "forbidden_phrases": ["send your password"]}]
    payload["gaps"].append("Demo test criteria are examples. Review phrase checks and expected behavior before relying on results.")
    return await svc.serialize(await svc.save(payload, "Created SSO demo", demo=True))


@router.get("")
async def list_skills(svc: SkillService = Depends(service)):
    skills = (await svc.session.exec(select(SkillRecord).where(SkillRecord.owner_id == svc.owner_id).order_by(SkillRecord.updated_at.desc()))).all()
    return [await svc.serialize(skill) for skill in skills]


@router.post("", status_code=201)
async def create_skill(body: CreateInput, svc: SkillService = Depends(service)):
    return await svc.serialize(await svc.create(body.workflow, body.source_ids, body.name))


@router.get("/{skill_id}")
async def get_skill(skill_id: str, svc: SkillService = Depends(service)):
    return await svc.serialize(await svc.get(skill_id))


@router.put("/{skill_id}")
async def edit_skill(skill_id: str, body: EditInput, svc: SkillService = Depends(service)):
    skill = await svc.get(skill_id)
    payload = await svc.assert_current(skill, body.version)
    payload.update(body.model_dump(exclude={"version"}))
    payload["status"] = "draft"
    return await svc.serialize(await svc.save(payload, "Edited draft", skill, body.version))


@router.get("/{skill_id}/versions")
async def versions(skill_id: str, svc: SkillService = Depends(service)):
    await svc.get(skill_id)
    revisions = (await svc.session.exec(select(SkillRevision).where(SkillRevision.skill_id == skill_id).order_by(SkillRevision.version.desc()))).all()
    return [{"id": r.id, "version": r.version, "name": json.loads(r.payload)["name"], "instructions": json.loads(r.payload)["instructions"], "created_at": r.created_at.isoformat(), "change_note": r.change_note, "status": json.loads(r.payload)["status"]} for r in revisions]


@router.post("/{skill_id}/refresh")
async def refresh(skill_id: str, body: VersionInput, svc: SkillService = Depends(service)):
    skill = await svc.get(skill_id)
    previous = await svc.assert_current(skill, body.version)
    sources = [source_dict(await svc.source(s)) for s in previous["source_ids"]]
    if sum(len(s["content"]) for s in sources) > 150000:
        raise HTTPException(422, "Select sources totaling at most 150000 characters per skill.")
    payload = await generate_draft(previous["workflow"], sources, previous["name"])
    payload["scenarios"] = previous["scenarios"]
    payload["slug"] = previous["slug"]
    payload["gaps"].append("Refreshed from current sources. Review changed instructions and existing scenario expectations before approval.")
    return await svc.serialize(await svc.save(payload, "Refreshed from current sources", skill, body.version))


@router.post("/{skill_id}/approve")
async def approve(skill_id: str, body: VersionInput, svc: SkillService = Depends(service)):
    skill = await svc.get(skill_id)
    payload = await svc.assert_current(skill, body.version, no_drift=True)
    payload["status"] = "approved"
    return await svc.serialize(await svc.save(payload, "Approved by owner", skill, body.version))


@router.post("/{skill_id}/test")
async def test_skill(skill_id: str, body: VersionInput, svc: SkillService = Depends(service)):
    return await svc.test(await svc.get(skill_id), body.version)


@router.get("/{skill_id}/export")
async def export_skill(skill_id: str, version: int | None = Query(default=None, ge=1), svc: SkillService = Depends(service)):
    skill = await svc.get(skill_id)
    if version is not None:
        await svc.assert_current(skill, version)
    archive = await svc.export(skill)
    return Response(archive, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{json.loads(skill.payload)["slug"]}.zip"'})
