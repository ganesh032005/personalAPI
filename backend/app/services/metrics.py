"""Queries over the daily metric entries (screen time, workouts, anything numeric)."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..database import upsert_stmt
from ..models import MetricEntry


def date_range(days: int, end: date | None = None) -> list[str]:
    end = end or date.today()
    return [(end - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]


def upsert(session: Session, day: str, metric: str, value: float, device: str = "", note: str = ""):
    stmt = upsert_stmt(
        session,
        MetricEntry,
        {"day": day, "metric": metric, "device": device, "value": value, "note": note},
        key=["day", "metric", "device"],
        update=lambda s: {"value": s.excluded.value, "note": s.excluded.note},
    )
    session.execute(stmt)


def remove(session: Session, day: str, metric: str, device: str = "") -> int:
    result = session.execute(
        delete(MetricEntry).where(
            MetricEntry.day == day, MetricEntry.metric == metric, MetricEntry.device == device
        )
    )
    return result.rowcount or 0


def series(session: Session, metric: str, days: int = 30) -> dict:
    """Daily values for the last `days` days, one list per device.

    Days with no data are None so charts show gaps instead of fake zeros.
    """
    labels = date_range(days)
    rows = session.execute(
        select(MetricEntry.day, MetricEntry.device, MetricEntry.value).where(
            MetricEntry.metric == metric, MetricEntry.day >= labels[0]
        )
    ).all()
    out: dict[str, dict[str, float]] = {}
    for day, device, value in rows:
        out.setdefault(device or "all", {})[day] = value
    return {
        "metric": metric,
        "days": labels,
        "series": {dev: [vals.get(d) for d in labels] for dev, vals in sorted(out.items())},
    }


def daily_totals(session: Session, metric: str, days: int) -> list[float | None]:
    """Per-day totals across all devices (None where nothing was logged)."""
    s = series(session, metric, days)
    totals: list[float | None] = [None] * len(s["days"])
    for vals in s["series"].values():
        for i, v in enumerate(vals):
            if v is not None:
                totals[i] = (totals[i] or 0) + v
    return totals


def day_total(session: Session, metric: str, day: str) -> float | None:
    return session.scalar(
        select(func.sum(MetricEntry.value)).where(MetricEntry.metric == metric, MetricEntry.day == day)
    )


def streak(values: list[float | None]) -> int:
    """Consecutive non-zero days ending today (or yesterday, if today isn't logged yet)."""
    count = 0
    for i, v in enumerate(reversed(values)):
        if v:
            count += 1
        elif i == 0:
            continue
        else:
            break
    return count


def summary(session: Session) -> dict:
    today = date.today().isoformat()
    screen7 = [v for v in daily_totals(session, "screen_time_min", 7) if v is not None]
    workouts = daily_totals(session, "workout_min", 30)
    return {
        "today": {
            "screen_time_min": day_total(session, "screen_time_min", today),
            "workout_min": day_total(session, "workout_min", today),
        },
        "screen_time_7d_avg_min": round(sum(screen7) / len(screen7)) if screen7 else None,
        "workout_days_30d": sum(1 for v in workouts if v),
        "workout_minutes_30d": round(sum(v for v in workouts if v)),
        "workout_streak": streak(workouts),
    }


def known_metrics(session: Session) -> list[dict]:
    rows = session.execute(
        select(
            MetricEntry.metric,
            func.count(),
            func.min(MetricEntry.day),
            func.max(MetricEntry.day),
        ).group_by(MetricEntry.metric)
    ).all()
    return [
        {"metric": m, "entries": n, "first_day": first, "last_day": last}
        for m, n, first, last in sorted(rows)
    ]
