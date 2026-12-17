"""Run the whole site with demo data, without touching your real database.

    python scripts/demo.py            # http://127.0.0.1:8000
    python scripts/demo.py --port 9000

Uses backend/data/demo.db (recreated each run), seeds 30 days of demo metrics,
page views and a message, and prints a one-time admin password for /admin.
Build the frontend first (npm run build in frontend/) to get the website;
otherwise only the API and /docs are served.
"""

import argparse
import os
import secrets
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8000)))
    args = parser.parse_args()

    db = BACKEND / "data" / "demo.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    db.unlink(missing_ok=True)

    password = secrets.token_urlsafe(9)
    os.environ.update(
        DATABASE_URL=f"sqlite:///{db.as_posix()}",
        ADMIN_PASSWORD=password,
        SECRET_KEY=secrets.token_urlsafe(48),
        API_KEY=os.environ.get("API_KEY") or secrets.token_urlsafe(24),
        ENVIRONMENT="demo",
    )

    import uvicorn
    from fastapi.testclient import TestClient

    from app.main import create_app
    from scripts import seed_demo

    with TestClient(create_app()):  # create tables and seed content
        pass
    seed_demo.main()

    print(f"\n  Demo running at http://127.0.0.1:{args.port}")
    print(f"  Admin console: http://127.0.0.1:{args.port}/admin  (password: {password})\n", flush=True)
    uvicorn.run("app.main:app", host="127.0.0.1", port=args.port, app_dir=str(BACKEND))


if __name__ == "__main__":
    main()
