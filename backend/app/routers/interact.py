"""Visitor-facing writes: the AI assistant, the contact form and page-view counting."""

from __future__ import annotations

import json
import logging
from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..config import Settings
from ..content import load_profile
from ..database import get_db, upsert_stmt
from ..models import ContactMessage, PageView
from ..ratelimit import rate_limit
from ..schemas import ChatIn, ChatOut, ContactIn, PageViewIn
from ..services import assistant
from ..services.knowledge import Retriever, build_documents

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["visitors"])

chat_limit = rate_limit("chat", "chat_limit_per_hour", 3600)


def _prepare(body: ChatIn, request: Request, db: Session):
    settings: Settings = request.app.state.settings
    name = load_profile(settings).get("about", {}).get("name", "the site owner")
    hits = Retriever(build_documents(db, settings), owner=name).search(body.question, k=5)
    # Everything the generator needs is plain data, so the DB session can close
    # before the response starts streaming.
    return assistant.answer_events(body.question, body.history, hits, settings, name)


@router.post(
    "/chat",
    response_model=ChatOut,
    dependencies=[Depends(chat_limit)],
    summary="Ask the AI assistant (JSON response)",
)
def chat(body: ChatIn, request: Request, db: Session = Depends(get_db)):
    answer, sources, mode = [], [], "retrieval"
    for event, data in _prepare(body, request, db):
        if event == "sources":
            sources = data["sources"]
        elif event == "delta":
            answer.append(data["text"])
        elif event == "done":
            mode = data["mode"]
    return {"answer": "".join(answer).strip(), "sources": sources, "mode": mode}


@router.post(
    "/chat/stream",
    dependencies=[Depends(chat_limit)],
    summary="Ask the AI assistant (Server-Sent Events)",
    response_description="text/event-stream with sources, delta, error and done events",
)
def chat_stream(body: ChatIn, request: Request, db: Session = Depends(get_db)):
    events = _prepare(body, request, db)

    def sse():
        try:
            for event, data in events:
                yield f"event: {event}\ndata: {json.dumps(data)}\n\n"
        except Exception:  # never leave the client hanging mid-stream
            log.exception("chat stream failed")
            yield 'event: error\ndata: {"message": "Something went wrong."}\n\n'
            yield 'event: done\ndata: {"mode": "retrieval"}\n\n'

    return StreamingResponse(
        sse(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post(
    "/contact",
    status_code=201,
    dependencies=[Depends(rate_limit("contact", "contact_limit_per_hour", 3600))],
    summary="Send me a message",
)
def contact(body: ContactIn, db: Session = Depends(get_db)):
    if body.website:  # honeypot field filled in: almost certainly a bot
        log.info("contact: dropped a message that filled the honeypot")
        return {"ok": True}
    db.add(
        ContactMessage(
            name=body.name.strip(), email=body.email, subject=body.subject.strip(), body=body.message.strip()
        )
    )
    db.commit()
    return {"ok": True}


@router.post(
    "/analytics/view",
    status_code=204,
    include_in_schema=False,
    dependencies=[Depends(rate_limit("view", "view_limit_per_minute", 60))],
)
def page_view(body: PageViewIn, db: Session = Depends(get_db)):
    stmt = upsert_stmt(
        db,
        PageView,
        {"day": date.today().isoformat(), "path": body.path, "count": 1},
        key=["day", "path"],
        update={"count": PageView.count + 1},
    )
    db.execute(stmt)
    db.commit()
