# Architecture

This document explains how the platform fits together and why it is built the
way it is.

## One process, two faces

A single FastAPI application serves everything:

- `/api/*`: the JSON API (routers in `backend/app/routers/`).
- `/docs`, `/openapi.json`: generated API documentation.
- Every other path: the built React app (`frontend/dist`). Unknown paths return
  `index.html`, so client-side routes such as `/projects/rag-chatbot` work on
  refresh. Paths under `/api` never fall through to the SPA; they return JSON 404s.

In development, Vite serves the frontend on port 5173 and proxies `/api` to
uvicorn on port 8000. In production both ship in one Docker image, so there is
one service to deploy and no CORS to configure for the site itself.

The app is built by a factory (`create_app(settings)`). Settings, the database
engine, the session factory and the rate limiter hang off `app.state` rather
than module globals, which is what lets every test spin up an isolated app with
its own database.

## Data model

| Table | Purpose | Key |
|---|---|---|
| `entries` | Daily numbers: screen time, workouts, anything | `(day, metric, device)` |
| `projects` | Portfolio projects, Markdown body, tags (JSON) | `id`, unique `slug` |
| `posts` | Blog posts, drafts and published | `id`, unique `slug` |
| `messages` | Contact form submissions | `id` |
| `page_views` | Cookie-free analytics counters | `(day, path)` |

`entries` keeps the exact layout from v2 of this API, so existing databases keep
working. Writes to `entries` and `page_views` are upserts
(`INSERT ... ON CONFLICT DO UPDATE`), generated per dialect so the same code runs
on SQLite and PostgreSQL. That makes logging idempotent: a script can re-send
today's running total every 15 minutes and the value is simply replaced.

Timestamps are stored as UTC through a small `UTCDateTime` type, because SQLite
drops timezone information.

## The RAG assistant

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as FastAPI
  participant K as Knowledge base
  participant C as Claude

  B->>A: POST /api/chat/stream {question, history}
  A->>K: build documents (profile, projects, posts, stats)
  K-->>A: top 5 chunks (TF-IDF cosine)
  A-->>B: event: sources
  A->>C: system prompt + context + question (streamed)
  loop tokens
    C-->>A: text delta
    A-->>B: event: delta
  end
  A-->>B: event: done {mode: "llm"}
```

1. **Documents** (`services/knowledge.py`) are rebuilt on every question from the
   live profile, projects, published posts (split into ~900-character chunks) and a
   one-paragraph summary of recent stats. The corpus is a few dozen chunks, so this
   takes milliseconds and answers are never stale.
2. **Retrieval** is TF-IDF with cosine similarity, plus a small synonym map that
   bridges everyday words to the site's vocabulary ("gym" to "workout", "college"
   to "education"). The site owner's name is a stopword because every document is
   about them. If nothing matches, the overview documents are used.
3. **Generation** (`services/assistant.py`) sends the chunks to Claude inside a
   `<context>` block, with a system prompt that restricts answers to that context,
   asks for short answers, and says to admit when something isn't known. The model
   runs at low effort, since these are short factual answers, and with server-side
   refusal fallbacks enabled.
4. **Streaming** uses Server-Sent Events over a POST. The browser reads the
   response body with a `ReadableStream` and an incremental SSE parser
   (`frontend/src/lib/sse.ts`, unit tested against split chunks and CRLF).
5. **Degradation:** without `ANTHROPIC_API_KEY`, or if the API call fails before
   any text is sent, the server builds an extractive answer from the best-matching
   sentence of each relevant document. The `mode` field tells the UI which one
   answered.

Why TF-IDF instead of embeddings? With this little content it retrieves well,
needs no extra service or model, is deterministic (easy to test), and costs
nothing. The retriever sits behind a two-method interface (`Retriever(docs)`,
`.search(query, k)`), so swapping in embeddings with pgvector is a contained
change.

## Security

- **Admin auth:** `POST /api/auth/login` checks `ADMIN_PASSWORD` in constant time
  and returns an HS256 JWT (12 hours). The frontend keeps it in `sessionStorage`
  and drops it when an admin call returns 401. Scripts use `X-API-Key` instead, so the password never
  lives in automation configs.
- **Rate limits** (per client IP, sliding window): login 10 per 15 minutes,
  contact 5 per hour, chat 30 per hour, page views 60 per minute. The limiter is
  in memory; with several replicas, move it to Redis.
- **Spam:** the contact form has a hidden honeypot field. Filled-in submissions
  get a normal-looking success response and are dropped.
- **Headers:** `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`
  and an `X-Request-ID` on every response.
- **Input validation:** Pydantic schemas cap every string at its column length,
  validate slugs, metric names and URLs (`http(s)` only), and clean tags.
  Markdown is rendered without raw HTML.
- **Privacy:** analytics store a counter per page per day. No cookies, no IP
  addresses, and admin pages aren't counted.

## Frontend

- React 18 + TypeScript (strict) + Vite, React Router, TanStack Query for
  caching and invalidation after admin edits.
- No UI framework: a hand-written design system in `styles.css` (CSS custom
  properties, light and dark themes that follow the OS or a saved toggle).
- Charts are small SVG components (`components/BarChart.tsx`) instead of a
  charting library. They follow a validated colour-blind-safe palette, cap bars
  at 24 px with rounded data ends, separate stacked segments with a 2 px gap,
  show a tooltip per day, and include a table view, so no information depends on
  colour alone.
- The admin console and dashboard are lazy-loaded; the public bundle is about
  135 KB gzipped, most of it React and the Markdown renderer.

## Testing

- `backend/tests/` (pytest, 57 tests): every router, auth paths, rate limits,
  honeypot, upserts and streaks, GitHub error mapping and stale-cache fallback,
  retrieval quality, SSE framing, the Claude path (with a stubbed stream) and the
  fallback when Claude fails, SPA routing and path-traversal safety.
- The same suite runs against PostgreSQL in CI (`TEST_DATABASE_URL`).
- `frontend/src/lib/*.test.ts` (Vitest): the SSE parser and formatting helpers.
- CI also builds the Docker image and smoke-tests the running container.
