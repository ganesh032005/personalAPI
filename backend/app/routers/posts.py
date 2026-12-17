from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..content import reading_minutes
from ..database import get_db, utcnow
from ..models import Post
from ..schemas import PostIn, PostOut, PostSummary, slugify
from ..security import is_admin, require_admin

router = APIRouter(prefix="/api/posts", tags=["blog"])


def _out(post: Post, model=PostOut):
    return model.model_validate(
        {
            **{c: getattr(post, c) for c in model.model_fields if c != "reading_minutes"},
            "reading_minutes": reading_minutes(post.body),
        }
    )


def _get(db: Session, slug: str, admin: bool) -> Post:
    post = db.scalar(select(Post).where(Post.slug == slug))
    if post is None or (not post.published and not admin):
        raise HTTPException(404, "Post not found")
    return post


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A post with that slug already exists") from None


@router.get("", response_model=list[PostSummary])
def list_posts(
    tag: str | None = None,
    include_drafts: bool = False,
    admin: bool = Depends(is_admin),
    db: Session = Depends(get_db),
):
    query = select(Post).order_by(Post.published_at.desc().nulls_first(), Post.id.desc())
    if not (include_drafts and admin):
        query = query.where(Post.published.is_(True))
    posts = list(db.scalars(query))
    if tag:
        posts = [p for p in posts if tag.lower() in (t.lower() for t in p.tags)]
    return [_out(p, PostSummary) for p in posts]


@router.get("/{slug}", response_model=PostOut)
def get_post(slug: str, admin: bool = Depends(is_admin), db: Session = Depends(get_db)):
    return _out(_get(db, slug, admin))


@router.post("", response_model=PostOut, status_code=201, dependencies=[Depends(require_admin)])
def create_post(data: PostIn, db: Session = Depends(get_db)):
    post = Post(
        **data.model_dump(exclude={"slug"}),
        slug=data.slug or slugify(data.title),
        published_at=utcnow() if data.published else None,
    )
    db.add(post)
    _commit(db)
    db.refresh(post)
    return _out(post)


@router.put("/{slug}", response_model=PostOut, dependencies=[Depends(require_admin)])
def update_post(slug: str, data: PostIn, db: Session = Depends(get_db)):
    post = _get(db, slug, admin=True)
    if data.published and not post.published:
        post.published_at = utcnow()
    for key, value in data.model_dump(exclude={"slug"}).items():
        setattr(post, key, value)
    post.slug = data.slug or post.slug
    _commit(db)
    db.refresh(post)
    return _out(post)


@router.delete("/{slug}", status_code=204, dependencies=[Depends(require_admin)])
def delete_post(slug: str, db: Session = Depends(get_db)):
    db.delete(_get(db, slug, admin=True))
    db.commit()
    return Response(status_code=204)
