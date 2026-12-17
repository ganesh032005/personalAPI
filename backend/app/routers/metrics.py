"""Daily numbers: screen time, workouts, anything numeric, logged by scripts or by hand."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import MetricEntry
from ..schemas import METRIC_RE, EntryOut, LogEntry
from ..security import require_admin
from ..services import metrics

router = APIRouter(prefix="/api", tags=["stats"])


@router.post("/log", dependencies=[Depends(require_admin)], summary="Save one daily value")
def log_entry(entry: LogEntry, db: Session = Depends(get_db)):
    """One row per day + metric + device. Sending the same key again overwrites it,
    so a script can re-send today's running total as often as it likes."""
    metrics.upsert(db, entry.day.isoformat(), entry.metric, entry.value, entry.device, entry.note)
    db.commit()
    return {"saved": 1}


@router.post("/log/bulk", dependencies=[Depends(require_admin)], summary="Save up to 500 values")
def log_bulk(entries: list[LogEntry], db: Session = Depends(get_db)):
    if len(entries) > 500:
        raise HTTPException(413, "At most 500 entries per request")
    for e in entries:
        metrics.upsert(db, e.day.isoformat(), e.metric, e.value, e.device, e.note)
    db.commit()
    return {"saved": len(entries)}


@router.delete("/log", dependencies=[Depends(require_admin)], summary="Delete one daily value")
def delete_entry(day: date, metric: str, device: str = "", db: Session = Depends(get_db)):
    removed = metrics.remove(db, day.isoformat(), metric, device.lower())
    db.commit()
    if not removed:
        raise HTTPException(404, "No such entry")
    return {"deleted": removed}


@router.get(
    "/log/recent",
    response_model=list[EntryOut],
    dependencies=[Depends(require_admin)],
    summary="Raw entries from the last N days",
)
def recent_entries(days: int = Query(14, ge=1, le=365), db: Session = Depends(get_db)):
    since = (date.today() - timedelta(days=days - 1)).isoformat()
    return list(
        db.scalars(
            select(MetricEntry)
            .where(MetricEntry.day >= since)
            .order_by(MetricEntry.day.desc(), MetricEntry.metric, MetricEntry.device)
        )
    )


@router.get("/stats/summary", summary="Today, 7-day average, workout streak")
def stats_summary(db: Session = Depends(get_db)):
    return metrics.summary(db)


@router.get("/stats/metrics", summary="Every metric that has data")
def stats_metrics(db: Session = Depends(get_db)):
    return metrics.known_metrics(db)


@router.get("/stats/{metric}", summary="Daily series per device")
def stats(
    metric: str = Path(pattern=METRIC_RE.pattern),
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    return metrics.series(db, metric, days)
