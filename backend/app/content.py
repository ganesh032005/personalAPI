"""File-based content: the profile (profile.json) and first-run seed data.

profile.json is re-read on every request, so edits show up without a restart.
Projects and posts live in the database (managed from the admin console); the
files in content/ only seed an empty database on first start.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import Settings
from .database import utcnow
from .models import Post, Project
from .schemas import slugify

PLACEHOLDER = "TODO"


def load_profile(settings: Settings) -> dict:
    data = json.loads((settings.content_dir / "profile.json").read_text(encoding="utf-8"))
    # Hide unfilled placeholders from visitors.
    for key in ("interests", "fun_facts"):
        data[key] = [x for x in data.get(key, []) if not str(x).startswith(PLACEHOLDER)]
    return data


def github_username(settings: Settings) -> str | None:
    if settings.github_username:
        return settings.github_username
    url = load_profile(settings).get("links", {}).get("github", "")
    return url.rstrip("/").rsplit("/", 1)[-1] or None


def reading_minutes(markdown: str) -> int:
    return max(1, round(len(re.findall(r"\w+", markdown)) / 220))


def parse_front_matter(text: str) -> tuple[dict, str]:
    """Minimal `---` front matter: `key: value` lines, lists as `[a, b]`."""
    meta: dict = {}
    if text.startswith("---"):
        _, head, body = text.split("---", 2)
        for line in head.strip().splitlines():
            if ":" not in line:
                continue
            k, v = (s.strip() for s in line.split(":", 1))
            if v.startswith("[") and v.endswith("]"):
                meta[k] = [x.strip() for x in v[1:-1].split(",") if x.strip()]
            elif v.lower() in ("true", "false"):
                meta[k] = v.lower() == "true"
            else:
                meta[k] = v.strip("\"'")
        text = body.lstrip("\n")
    return meta, text


def seed(session: Session, settings: Settings) -> None:
    """Fill empty tables from content/ on first start."""
    content: Path = settings.content_dir

    if not session.scalar(select(func.count()).select_from(Project)):
        seed_file = content / "projects.json"
        if seed_file.exists():
            for i, p in enumerate(json.loads(seed_file.read_text(encoding="utf-8"))):
                session.add(
                    Project(
                        slug=p.get("slug") or slugify(p["name"]),
                        name=p["name"],
                        summary=p.get("summary", ""),
                        body=p.get("body", ""),
                        tags=p.get("tags", []),
                        repo_url=p.get("repo_url"),
                        live_url=p.get("live_url"),
                        featured=p.get("featured", False),
                        sort_order=p.get("sort_order", i),
                    )
                )

    if not session.scalar(select(func.count()).select_from(Post)):
        for path in sorted((content / "posts").glob("*.md")):
            meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
            published = bool(meta.get("published", True))
            session.add(
                Post(
                    slug=meta.get("slug") or slugify(path.stem),
                    title=meta.get("title", path.stem),
                    summary=meta.get("summary", ""),
                    body=body,
                    tags=meta.get("tags", []),
                    published=published,
                    published_at=utcnow() if published else None,
                )
            )

    session.commit()
