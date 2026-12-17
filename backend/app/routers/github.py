from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException, Query, Request

from ..config import Settings
from ..content import github_username
from ..services import github as gh

router = APIRouter(prefix="/api/github", tags=["github"])


def _call(request: Request, fn, *args):
    settings: Settings = request.app.state.settings
    user = github_username(settings)
    if not user:
        raise HTTPException(404, "No GitHub username configured (links.github in profile.json)")
    try:
        return fn(user, *args, token=settings.github_token)
    except httpx.HTTPStatusError as e:
        code = e.response.status_code
        if code in (403, 429):
            raise HTTPException(503, "GitHub rate limit hit; try later or set GITHUB_TOKEN") from None
        if code == 404:
            raise HTTPException(404, f"GitHub user '{user}' not found") from None
        raise HTTPException(502, f"GitHub returned {code}") from None
    except httpx.HTTPError:
        raise HTTPException(502, "Could not reach GitHub") from None


@router.get("", summary="Profile, language mix, stars and recent repos")
def github_summary(request: Request):
    return _call(request, gh.summary)


@router.get("/repos", summary="All public repos")
def github_repos(request: Request):
    return _call(request, gh.repos)


@router.get("/activity", summary="Commits per day from public push events")
def github_activity(request: Request, days: int = Query(30, ge=1, le=90)):
    return _call(request, gh.activity, days)
