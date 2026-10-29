"""Persistent workbench records. Revisions and test runs retain immutable JSON snapshots."""
from datetime import datetime
from uuid import uuid4

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class SkillSource(SQLModel, table=True):
    __tablename__ = "skill_sources"
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    owner_id: str = Field(foreign_key="users.id", index=True)
    title: str
    content: str
    checksum: str
    revision: int = 1
    document_id: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class SkillRecord(SQLModel, table=True):
    __tablename__ = "skills"
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    owner_id: str = Field(foreign_key="users.id", index=True)
    version: int = 1
    payload: str
    demo: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class SkillRevision(SQLModel, table=True):
    __tablename__ = "skill_revisions"
    __table_args__ = (UniqueConstraint("skill_id", "version"),)
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    skill_id: str = Field(foreign_key="skills.id", index=True)
    version: int
    payload: str
    change_note: str
    created_at: datetime = Field(default_factory=datetime.utcnow)


class SkillRun(SQLModel, table=True):
    __tablename__ = "skill_runs"
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    skill_id: str = Field(foreign_key="skills.id", index=True)
    skill_version: int
    payload: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
