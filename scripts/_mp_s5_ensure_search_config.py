"""Ensure synthetic candidates have SearchConfig so /app skips onboarding."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import build_engine
from backend.app.models import SearchConfig, User


def main() -> int:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL required")
    eng = build_engine(url)
    db = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)()
    added = 0
    try:
        for email in ("mp5.candidate@example.test", "mp5.candidate2@example.test"):
            user = db.scalar(select(User).where(User.email == email))
            if user is None:
                print(f"missing {email}")
                continue
            if db.scalar(select(SearchConfig).where(SearchConfig.user_id == user.id)) is None:
                db.add(
                    SearchConfig(
                        user_id=user.id,
                        keywords=["Software Engineer"],
                        location="Bengaluru",
                        easy_apply_only=False,
                        experience_level=["Mid-Senior level"],
                        job_type=["Full-time"],
                        on_site=["Remote"],
                    )
                )
                added += 1
        admin = db.scalar(select(User).where(User.email == "mp5.admin@example.test"))
        if admin is not None and not admin.is_admin:
            admin.is_admin = True
            added += 1
        db.commit()
        print({"updated": added})
        return 0
    finally:
        db.close()
        eng.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
