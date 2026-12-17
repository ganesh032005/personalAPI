"""Fill the database with fake numbers, messages and page views so every chart has data.

    python scripts/seed_demo.py           # add 30 days of demo data
    python scripts/seed_demo.py --clear   # remove only the demo rows (real data is kept)

Run from the backend/ folder. Uses the same DATABASE_URL as the app.
"""

import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete

from app.config import Settings
from app.database import init_db, make_engine, make_session_factory, upsert_stmt
from app.models import ContactMessage, MetricEntry, PageView
from app.services import metrics

NOTE = "demo"
DEMO_EMAIL = "demo@example.com"


def main() -> None:
    settings = Settings()
    engine = make_engine(settings.database_url)
    init_db(engine)
    session = make_session_factory(engine)()

    if "--clear" in sys.argv:
        n = session.execute(delete(MetricEntry).where(MetricEntry.note == NOTE)).rowcount
        m = session.execute(delete(ContactMessage).where(ContactMessage.email == DEMO_EMAIL)).rowcount
        session.commit()
        print(f"Removed {n} demo entries and {m} demo messages (demo page views are kept)")
        return

    rng = random.Random(7)
    paths = ["/", "/projects", "/blog", "/dashboard", "/ask", "/blog/how-this-site-works"]
    for i in range(30):
        day = (date.today() - timedelta(days=i)).isoformat()
        metrics.upsert(session, day, "screen_time_min", rng.randint(150, 330), "phone", NOTE)
        metrics.upsert(session, day, "screen_time_min", rng.randint(180, 420), "laptop", NOTE)
        if rng.random() < 0.6:
            metrics.upsert(session, day, "workout_min", rng.choice([25, 30, 40, 45, 60]), "", NOTE)
        for path in paths:
            n = rng.randint(0, 12 if path == "/" else 5)
            if n:
                session.execute(
                    upsert_stmt(
                        session,
                        PageView,
                        {"day": day, "path": path, "count": n},
                        key=["day", "path"],
                        update={"count": n},
                    )
                )
    session.add(
        ContactMessage(
            name="Demo Visitor",
            email=DEMO_EMAIL,
            subject="Loved the RAG assistant",
            body="Hi! This is a demo message so the inbox isn't empty. Delete it any time.",
        )
    )
    session.commit()
    print("Seeded 30 days of demo metrics, page views and one demo message")


if __name__ == "__main__":
    main()
