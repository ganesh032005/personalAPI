from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Project
from ..schemas import ProjectIn, ProjectOut, slugify
from ..security import require_admin

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _get(db: Session, slug: str) -> Project:
    project = db.scalar(select(Project).where(Project.slug == slug))
    if project is None:  # v2 looked projects up by name; keep that working
        project = db.scalar(select(Project).where(func.lower(Project.name) == slug.lower()))
    if project is None:
        raise HTTPException(404, "Project not found")
    return project


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A project with that slug already exists") from None


@router.get("", response_model=list[ProjectOut])
def list_projects(featured: bool | None = None, tag: str | None = None, db: Session = Depends(get_db)):
    query = select(Project).order_by(Project.sort_order, Project.id)
    if featured is not None:
        query = query.where(Project.featured.is_(featured))
    projects = list(db.scalars(query))
    if tag:
        projects = [p for p in projects if tag.lower() in (t.lower() for t in p.tags)]
    return projects


@router.get("/{slug}", response_model=ProjectOut)
def get_project(slug: str, db: Session = Depends(get_db)):
    return _get(db, slug)


@router.post("", response_model=ProjectOut, status_code=201, dependencies=[Depends(require_admin)])
def create_project(data: ProjectIn, db: Session = Depends(get_db)):
    project = Project(**data.model_dump(exclude={"slug"}), slug=data.slug or slugify(data.name))
    db.add(project)
    _commit(db)
    db.refresh(project)
    return project


@router.put("/{slug}", response_model=ProjectOut, dependencies=[Depends(require_admin)])
def update_project(slug: str, data: ProjectIn, db: Session = Depends(get_db)):
    project = _get(db, slug)
    for key, value in data.model_dump(exclude={"slug"}).items():
        setattr(project, key, value)
    project.slug = data.slug or project.slug
    _commit(db)
    db.refresh(project)
    return project


@router.delete("/{slug}", status_code=204, dependencies=[Depends(require_admin)])
def delete_project(slug: str, db: Session = Depends(get_db)):
    db.delete(_get(db, slug))
    db.commit()
    return Response(status_code=204)
