"""FastAPI application factory.

    uvicorn app.main:app --reload          (from the backend/ folder)

Serves the JSON API under /api, interactive docs at /docs, and - once the
React frontend has been built - the website itself for every other path.
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import content
from .config import VERSION, Settings
from .database import init_db, make_engine, make_session_factory
from .ratelimit import RateLimiter
from .routers import admin, github, interact, metrics, posts, projects, public

log = logging.getLogger("personal_api")

DESCRIPTION = """
A personal platform API: profile, projects, blog, live GitHub stats, daily
life metrics (screen time, workouts), a contact inbox, privacy-friendly
analytics, and an AI assistant that answers questions about me using
retrieval-augmented generation.

**Auth:** read endpoints are public. Writes need either `Authorization: Bearer <token>`
(from `POST /api/auth/login`) or `X-API-Key`.
"""


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(engine)
        with session_factory() as session:
            content.seed(session, settings)
        if not settings.secret_key and settings.admin_password:
            log.warning("SECRET_KEY is not set: admin sessions will end whenever the server restarts")
        elif settings.secret_key and len(settings.secret_key) < 32:
            log.warning("SECRET_KEY is shorter than 32 characters; use a longer random value")
        if not settings.admin_configured:
            log.warning("ADMIN_PASSWORD and API_KEY are unset: admin features and /api/log are disabled")
        yield
        engine.dispose()

    app = FastAPI(
        title="Personal API",
        version=VERSION,
        description=DESCRIPTION,
        lifespan=lifespan,
        openapi_tags=[
            {"name": "profile", "description": "Who I am, from profile.json"},
            {"name": "projects", "description": "Portfolio projects (admin can edit)"},
            {"name": "blog", "description": "Markdown blog posts (admin can edit)"},
            {"name": "github", "description": "Live GitHub data, cached for 10 minutes"},
            {"name": "stats", "description": "Daily numbers: screen time, workouts, anything"},
            {"name": "visitors", "description": "AI assistant and contact form"},
            {"name": "admin", "description": "Admin console endpoints"},
            {"name": "meta", "description": "Health checks"},
        ],
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.limiter = RateLimiter()

    origins = settings.cors_origin_list
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        start = time.perf_counter()
        response = await call_next(request)
        ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/api"):
            log.info(
                "%s %s %s %.0fms id=%s",
                request.method,
                request.url.path,
                response.status_code,
                ms,
                request_id,
            )
        return response

    for module in (public, projects, posts, github, metrics, interact):
        app.include_router(module.router)
    app.include_router(admin.auth_router)
    app.include_router(admin.router)

    _mount_frontend(app, settings.frontend_dist)
    return app


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    index = dist / "index.html"

    if not index.exists():

        @app.get("/", include_in_schema=False)
        def no_frontend():
            return JSONResponse(
                {
                    "message": "API is running. Build the website with `npm run build` in frontend/.",
                    "api": "/api",
                    "docs": "/docs",
                }
            )

        return

    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
    root = dist.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(404, "Not Found")
        candidate = (dist / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        # Client-side routes (/projects/x, /admin, ...) all load the app shell.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


app = create_app()
