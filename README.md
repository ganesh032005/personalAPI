# Personal API Platform

[![CI](https://github.com/ganesh032005/personalAPI/actions/workflows/ci.yml/badge.svg)](https://github.com/ganesh032005/personalAPI/actions/workflows/ci.yml)

A full-stack personal platform: a portfolio website, a public JSON API, a live
"life and code" dashboard, an admin console, and an **AI assistant that answers
questions about me using retrieval-augmented generation (RAG)** on Claude.

FastAPI · SQLAlchemy · PostgreSQL/SQLite · React · TypeScript · Vite · Claude API · Docker · GitHub Actions

![Home page](docs/screenshots/home.jpg)

| Ask my AI (RAG, streamed) | Live dashboard (dark mode) |
|---|---|
| ![Ask my AI](docs/screenshots/ask.jpg) | ![Dashboard](docs/screenshots/dashboard-dark.jpg) |
| **Admin console** | **Mobile** |
| ![Admin](docs/screenshots/admin.jpg) | <img src="docs/screenshots/mobile.jpg" width="260" alt="Mobile view"> |

## Features

- **Portfolio site**: hero, featured projects with tag filters, a Markdown blog,
  skills, and a contact form. Responsive, light/dark themes, accessible markup.
- **Ask my AI**: a RAG pipeline over my profile, projects, posts and live stats.
  TF-IDF retrieval picks the most relevant chunks, Claude answers grounded in
  them, and the answer streams token by token over Server-Sent Events with
  source links. Without an API key it falls back to an extractive answer, so it
  never breaks.
- **Live dashboard**: screen time (per device), workouts and GitHub commits as
  hand-built SVG charts with tooltips and table views, plus language stats and
  recently pushed repos.
- **Admin console** (JWT login): create and edit projects and posts with a live
  Markdown preview, read the contact inbox, log metrics by hand, and see page-view
  analytics.
- **Public JSON API** with interactive OpenAPI docs at `/docs`.
- **Automation**: a script sends laptop screen time from ActivityWatch; phone
  automations can post anything else with an API key.
- **Production concerns**: rate limiting, honeypot spam trap, security headers,
  request IDs, a health check, cookie-free analytics, stale-while-error caching
  for GitHub, and one Docker image that serves both API and site.

## Architecture

```mermaid
flowchart LR
  subgraph Browser
    SPA["React SPA<br/>(Vite, TypeScript,<br/>TanStack Query)"]
  end
  subgraph Server["FastAPI app (one container)"]
    API["/api routers"]
    RAG["RAG assistant<br/>retriever + prompt"]
    Static["Static files<br/>(built SPA)"]
  end
  DB[("SQLite or<br/>PostgreSQL")]
  GH["GitHub API"]
  Claude["Claude API"]
  Scripts["Scripts and phone<br/>automations"]

  SPA -- "JSON / SSE" --> API
  SPA -. "HTML, JS, CSS" .-> Static
  API --> DB
  API -- "cached 10 min" --> GH
  API --> RAG --> Claude
  Scripts -- "X-API-Key" --> API
```

More detail (request flow, data model, design decisions) is in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

```
backend/
  app/
    main.py            app factory, middleware, SPA serving
    config.py          settings from environment variables
    models.py          SQLAlchemy models (projects, posts, messages, metrics, views)
    security.py        JWT + API-key auth
    ratelimit.py       sliding-window rate limiter
    routers/           public, projects, posts, github, metrics, visitors, admin
    services/          github client, metrics queries, knowledge base, assistant
  content/             profile.json, seed projects and posts
  scripts/             demo mode, demo data, ActivityWatch sync
  tests/               pytest suite (SQLite and PostgreSQL)
frontend/
  src/pages            Home, Projects, Blog, Dashboard, Ask
  src/admin            admin console screens
  src/components       layout, charts, chat, forms
  src/lib              API client, SSE parser, formatting (unit tested)
```

## Quick start

You need Python 3.11+ and Node 18+.

```bash
# backend
python -m venv .venv
.venv/Scripts/activate            # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements-dev.txt

# frontend
cd frontend && npm install && npm run build && cd ..

# run everything with demo data (throwaway database, one-time admin password printed)
python backend/scripts/demo.py
```

Open http://127.0.0.1:8000. The admin console is at `/admin` and the API docs
are at `/docs`.

### Development

Run the API and the Vite dev server side by side (hot reload on both):

```bash
cp .env.example .env                                      # optional settings
uvicorn app.main:app --app-dir backend --reload           # http://127.0.0.1:8000
npm --prefix frontend run dev                             # http://127.0.0.1:5173 (proxies /api)
```

### Configuration

Everything is optional; see [.env.example](.env.example).

| Variable | Purpose |
|---|---|
| `ADMIN_PASSWORD` | Enables the admin console |
| `SECRET_KEY` | Signs admin tokens (set it, or sessions end on restart) |
| `API_KEY` | For scripts that log data (`X-API-Key` header) |
| `ANTHROPIC_API_KEY` | Turns on Claude answers in "Ask my AI" |
| `ASSISTANT_MODEL` | Claude model for the assistant (default `claude-opus-5-5`) |
| `GITHUB_TOKEN` | Raises the GitHub rate limit from 60 to 5,000/hour |
| `DATABASE_URL` | PostgreSQL URL; defaults to SQLite in `backend/data/` |
| `CORS_ORIGINS` | Comma-separated origins allowed to call the API |

## Tests and quality

```bash
cd backend && pytest            # 57 API tests: auth, rate limits, RAG, SSE, SPA routing...
ruff check . && ruff format --check .
cd ../frontend && npm test      # SSE parser and formatting helpers
npm run typecheck
```

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs the backend
suite on SQLite **and PostgreSQL**, lints, type-checks and builds the frontend,
then builds the Docker image and smoke-tests it.

## The API

Read endpoints are public. Writes need `Authorization: Bearer <token>` (from
`POST /api/auth/login`) or `X-API-Key`.

| Endpoint | Returns |
|---|---|
| `GET /api/profile`, `/api/about`, `/api/skills`, `/api/links`, `/api/interests`, `/api/fun-fact` | Profile info from `content/profile.json` |
| `GET /api/projects?featured=&tag=`, `/api/projects/{slug}` | Projects (admin: `POST`, `PUT`, `DELETE`) |
| `GET /api/posts?tag=`, `/api/posts/{slug}` | Published posts (admin: drafts, `POST`, `PUT`, `DELETE`) |
| `GET /api/github`, `/api/github/repos`, `/api/github/activity?days=30` | Live GitHub stats, cached 10 minutes |
| `GET /api/stats/summary`, `/api/stats/metrics`, `/api/stats/{metric}?days=30` | Daily metrics, streaks and averages |
| `POST /api/log`, `POST /api/log/bulk`, `DELETE /api/log` | Write daily values (auth) |
| `POST /api/chat`, `POST /api/chat/stream` | Ask the assistant (JSON or Server-Sent Events) |
| `POST /api/contact` | Contact form (rate limited, spam trap) |
| `POST /api/auth/login`, `GET /api/admin/overview`, `/api/admin/messages`, `/api/admin/analytics` | Admin |
| `GET /api/health` | Liveness, database and assistant status |

```bash
# ask the assistant
curl -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" -d '{"question": "What has Ganesh built?"}'

# log today's phone screen time (same day + metric + device overwrites)
curl -X POST http://127.0.0.1:8000/api/log \
  -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"metric": "screen_time_min", "device": "phone", "value": 245}'
```

## Feeding the dashboard

- **Laptop screen time:** install [ActivityWatch](https://activitywatch.net), set
  `API_KEY` (and `API_URL` if deployed), and schedule
  `python backend/scripts/laptop_screen_time.py` every 15 minutes (Task Scheduler on
  Windows, cron elsewhere).
- **Phone screen time and workouts:** any automation app that can send an HTTP POST
  (Tasker, MacroDroid, iOS Shortcuts) can call `POST /api/log` with the API key.
- **Anything else:** metric names are free-form (`steps`, `sleep_h`, ...) and show up
  in `/api/stats/{metric}` and the admin console.

## Content

- **Profile** (name, tagline, skills, links, interests, fun facts):
  `backend/content/profile.json`. Edits apply on the next request. Entries starting
  with `TODO` are hidden.
- **Projects and posts** live in the database and are edited in the admin console.
  `content/projects.json` and `content/posts/*.md` only seed an empty database.

## Deploy

The Docker image serves the API and the site from one container:

```bash
docker build -t personal-api .
docker run -p 8000:8000 -v personal-data:/app/backend/data \
  -e ADMIN_PASSWORD=... -e SECRET_KEY=... -e ANTHROPIC_API_KEY=... personal-api
```

- **Render:** `render.yaml` is a ready-made blueprint (Docker + persistent disk, which
  needs a paid instance; on the free plan, drop the disk and point `DATABASE_URL` at a
  free PostgreSQL such as Neon or Supabase).
- **Fly.io / Railway:** deploy the Dockerfile and mount a volume at
  `/app/backend/data`, or set `DATABASE_URL` to a managed PostgreSQL.
- **docker compose:** `docker compose up --build` runs the app with PostgreSQL.

SQLite needs a persistent disk; on hosts with an ephemeral filesystem, use
PostgreSQL via `DATABASE_URL`.

## Roadmap ideas

- Embedding-based retrieval (pgvector) once the content outgrows TF-IDF
- Email notifications for new contact messages
- Alembic migrations for schema changes
- Image uploads for project pages
