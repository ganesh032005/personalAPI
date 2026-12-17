"""Admin authentication.

Two ways in, both checked by `require_admin`:
  * `Authorization: Bearer <jwt>` - issued by POST /api/auth/login (admin console)
  * `X-API-Key: <API_KEY>`        - for scripts and phone automations
"""

from __future__ import annotations

import secrets
from datetime import timedelta

import jwt
from fastapi import Header, HTTPException, Request

from .config import Settings
from .database import utcnow

ALGORITHM = "HS256"


def create_token(settings: Settings) -> tuple[str, int]:
    ttl = timedelta(minutes=settings.token_ttl_minutes)
    now = utcnow()
    payload = {"sub": "admin", "iat": now, "exp": now + ttl}
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM), int(ttl.total_seconds())


def token_is_valid(token: str, settings: Settings) -> bool:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return False
    return payload.get("sub") == "admin"


def password_matches(given: str, settings: Settings) -> bool:
    expected = settings.admin_password
    return bool(expected) and secrets.compare_digest(given.encode(), expected.encode())


def is_admin(
    request: Request,
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
) -> bool:
    """True when the request carries valid admin credentials. Never raises."""
    settings: Settings = request.app.state.settings
    bearer = authorization and authorization.lower().startswith("bearer ")
    if bearer and token_is_valid(authorization[7:].strip(), settings):
        return True
    if x_api_key and settings.api_key:
        return secrets.compare_digest(x_api_key.encode(), settings.api_key.encode())
    return False


def require_admin(
    request: Request,
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
) -> None:
    settings: Settings = request.app.state.settings
    if not settings.admin_configured:
        raise HTTPException(503, "Admin access is disabled: set ADMIN_PASSWORD or API_KEY")
    if not is_admin(request, authorization, x_api_key):
        raise HTTPException(
            401,
            "Invalid or missing credentials (Bearer token or X-API-Key)",
            headers={"WWW-Authenticate": "Bearer"},
        )
