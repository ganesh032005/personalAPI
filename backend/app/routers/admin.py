"""Admin console API: login, overview numbers, inbox and analytics."""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..database import get_db
from ..models import ContactMessage, MetricEntry, PageView, Post, Project
from ..ratelimit import rate_limit
from ..schemas import LoginIn, MessageOut, MessagePatch, TokenOut
from ..security import create_token, password_matches, require_admin
from ..services.metrics import date_range

auth_router = APIRouter(prefix="/api/auth", tags=["admin"])
router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@auth_router.post(
    "/login",
    response_model=TokenOut,
    dependencies=[Depends(rate_limit("login", "login_limit_per_15min", 900))],
)
def login(body: LoginIn, request: Request):
    settings: Settings = request.app.state.settings
    if not settings.admin_password:
        raise HTTPException(503, "Admin login is disabled: set ADMIN_PASSWORD")
    if not password_matches(body.password, settings):
        raise HTTPException(401, "Wrong password")
    token, expires_in = create_token(settings)
    return {"access_token": token, "expires_in": expires_in}


@auth_router.get("/me", dependencies=[Depends(require_admin)])
def me():
    return {"user": "admin"}


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    def count(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0

    since = (date.today() - timedelta(days=29)).isoformat()
    return {
        "projects": count(Project),
        "posts": count(Post, Post.published.is_(True)),
        "drafts": count(Post, Post.published.is_(False)),
        "messages": count(ContactMessage),
        "unread_messages": count(ContactMessage, ContactMessage.read.is_(False)),
        "metric_entries": count(MetricEntry),
        "views_30d": db.scalar(select(func.sum(PageView.count)).where(PageView.day >= since)) or 0,
    }


@router.get("/messages", response_model=list[MessageOut])
def messages(unread: bool = False, db: Session = Depends(get_db)):
    query = select(ContactMessage).order_by(ContactMessage.created_at.desc(), ContactMessage.id.desc())
    if unread:
        query = query.where(ContactMessage.read.is_(False))
    return list(db.scalars(query))


def _message(db: Session, message_id: int) -> ContactMessage:
    msg = db.get(ContactMessage, message_id)
    if msg is None:
        raise HTTPException(404, "Message not found")
    return msg


@router.patch("/messages/{message_id}", response_model=MessageOut)
def update_message(message_id: int, body: MessagePatch, db: Session = Depends(get_db)):
    msg = _message(db, message_id)
    msg.read = body.read
    db.commit()
    return msg


@router.delete("/messages/{message_id}", status_code=204)
def delete_message(message_id: int, db: Session = Depends(get_db)):
    db.delete(_message(db, message_id))
    db.commit()
    return Response(status_code=204)


@router.get("/analytics")
def analytics(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db)):
    labels = date_range(days)
    rows = db.execute(
        select(PageView.day, PageView.path, PageView.count).where(PageView.day >= labels[0])
    ).all()
    per_day: Counter = Counter()
    per_path: Counter = Counter()
    for day, path, n in rows:
        per_day[day] += n
        per_path[path] += n
    return {
        "days": labels,
        "views": [per_day.get(d, 0) for d in labels],
        "total": sum(per_day.values()),
        "top_paths": [{"path": p, "views": n} for p, n in per_path.most_common(10)],
    }
