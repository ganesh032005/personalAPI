"""Profile, health and API index: the read-only basics."""

from __future__ import annotations

import random

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import VERSION, Settings
from ..content import load_profile
from ..database import get_db

router = APIRouter(prefix="/api", tags=["profile"])


def settings_dep(request: Request) -> Settings:
    return request.app.state.settings


@router.get("", summary="API index")
def index(settings: Settings = Depends(settings_dep)):
    name = load_profile(settings).get("about", {}).get("name", "me")
    return {
        "message": f"Hi, I'm {name}. This is my personal API.",
        "version": VERSION,
        "docs": "/docs",
        "endpoints": {
            "profile": [
                "/api/profile",
                "/api/about",
                "/api/skills",
                "/api/links",
                "/api/interests",
                "/api/fun-fact",
            ],
            "content": ["/api/projects", "/api/projects/{slug}", "/api/posts", "/api/posts/{slug}"],
            "github": ["/api/github", "/api/github/repos", "/api/github/activity?days=30"],
            "stats": ["/api/stats/summary", "/api/stats/metrics", "/api/stats/{metric}?days=30"],
            "assistant": ["POST /api/chat", "POST /api/chat/stream"],
            "contact": ["POST /api/contact"],
            "admin": [
                "POST /api/auth/login",
                "/api/admin/overview",
                "/api/admin/messages",
                "/api/admin/analytics",
                "POST /api/log",
            ],
        },
    }


@router.get("/health", tags=["meta"], summary="Liveness and dependency status")
def health(settings: Settings = Depends(settings_dep), db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except Exception:  # pragma: no cover - only when the DB is down
        database = "unavailable"
    return {
        "status": "ok" if database == "ok" else "degraded",
        "version": VERSION,
        "database": database,
        "assistant": "llm" if settings.assistant_uses_llm else "retrieval",
        "admin_enabled": settings.admin_configured,
    }


@router.get("/profile", summary="Everything from profile.json in one call")
def profile(settings: Settings = Depends(settings_dep)):
    return load_profile(settings)


@router.get("/about")
def about(settings: Settings = Depends(settings_dep)):
    return load_profile(settings)["about"]


@router.get("/skills")
def skills(settings: Settings = Depends(settings_dep)):
    return load_profile(settings).get("skills", {})


@router.get("/links")
def links(settings: Settings = Depends(settings_dep)):
    return load_profile(settings).get("links", {})


@router.get("/interests")
def interests(settings: Settings = Depends(settings_dep)):
    return load_profile(settings).get("interests", [])


@router.get("/fun-fact")
def fun_fact(settings: Settings = Depends(settings_dep)):
    facts = load_profile(settings).get("fun_facts", [])
    if not facts:
        raise HTTPException(404, "No fun facts yet")
    return {"fact": random.choice(facts)}
