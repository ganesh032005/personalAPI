from __future__ import annotations

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
METRIC_RE = re.compile(r"^[a-z0-9_]{1,40}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:80] or "item"


def _clean_tags(tags: list[str]) -> list[str]:
    seen: list[str] = []
    for t in tags:
        t = t.strip()
        if t and t.lower() not in (s.lower() for s in seen):
            seen.append(t[:30])
    return seen[:12]


def _check_slug(v: str | None) -> str | None:
    if v is not None and not SLUG_RE.match(v):
        raise ValueError("slug must be lowercase words joined by hyphens")
    return v


def _check_url(v: str | None) -> str | None:
    if v in (None, ""):
        return None
    if not v.startswith(("https://", "http://")):
        raise ValueError("must start with http:// or https://")
    return v


# ---------- projects ----------


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(default=None, max_length=80)
    summary: str = Field(default="", max_length=300)
    body: str = Field(default="", max_length=50_000, description="Markdown")
    tags: list[str] = Field(default_factory=list)
    repo_url: str | None = Field(default=None, max_length=300)
    live_url: str | None = Field(default=None, max_length=300)
    featured: bool = False
    sort_order: int = 0

    _slug = field_validator("slug")(_check_slug)
    _urls = field_validator("repo_url", "live_url")(_check_url)
    _tags = field_validator("tags")(_clean_tags)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    summary: str
    body: str
    tags: list[str]
    repo_url: str | None
    live_url: str | None
    featured: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime


# ---------- posts ----------


class PostIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=120)
    summary: str = Field(default="", max_length=400)
    body: str = Field(default="", max_length=200_000, description="Markdown")
    tags: list[str] = Field(default_factory=list)
    published: bool = False

    _slug = field_validator("slug")(_check_slug)
    _tags = field_validator("tags")(_clean_tags)


class PostSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str
    summary: str
    tags: list[str]
    published: bool
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    reading_minutes: int


class PostOut(PostSummary):
    body: str


# ---------- contact ----------


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=200)
    subject: str = Field(default="", max_length=150)
    message: str = Field(min_length=10, max_length=5000)
    website: str = Field(default="", max_length=200, description="Leave empty (spam trap)")

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip()
        if not EMAIL_RE.match(v):
            raise ValueError("not a valid email address")
        return v


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    subject: str
    body: str
    read: bool
    created_at: datetime


class MessagePatch(BaseModel):
    read: bool


# ---------- metrics ----------


class LogEntry(BaseModel):
    metric: str = Field(description="e.g. screen_time_min, workout_min, steps")
    value: float
    day: date = Field(default_factory=date.today)
    device: str = Field(default="", max_length=30, description="e.g. phone, laptop")
    note: str = Field(default="", max_length=200)

    @field_validator("metric")
    @classmethod
    def _metric(cls, v: str) -> str:
        if not METRIC_RE.match(v):
            raise ValueError("metric must be lowercase letters, digits or underscores")
        return v

    @field_validator("device")
    @classmethod
    def _device(cls, v: str) -> str:
        return v.strip().lower()


class EntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day: str
    metric: str
    device: str
    value: float
    note: str


# ---------- auth ----------


class LoginIn(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


# ---------- chat ----------


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    history: list[ChatTurn] = Field(default_factory=list, max_length=12)


class ChatSource(BaseModel):
    title: str
    kind: str
    url: str | None = None


class ChatOut(BaseModel):
    answer: str
    sources: list[ChatSource]
    mode: Literal["llm", "retrieval"]


# ---------- analytics ----------


class PageViewIn(BaseModel):
    path: str = Field(min_length=1, max_length=200)

    @field_validator("path")
    @classmethod
    def _path(cls, v: str) -> str:
        v = v.split("?", 1)[0].split("#", 1)[0]
        if not v.startswith("/") or not re.match(r"^[A-Za-z0-9/_\-.]*$", v):
            raise ValueError("path must look like /some/page")
        return v.rstrip("/") or "/"
