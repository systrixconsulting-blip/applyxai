"""
Create or refresh a verified local candidate for browser E2E (R2 smoke).

Run from project root:
    python scripts/create_e2e_candidate.py

Uses DATABASE_URL from .env via backend settings. Does not print secrets.
"""

from __future__ import annotations

import sys
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.security import hash_password
from backend.app.models import ApplicationPreferences, SearchConfig, User, UserProfile

DEFAULT_EMAIL = "e2e.r2@applyxai.local"
DEFAULT_PASSWORD = "E2eR2-Smoke!2026ApplyX"


def ensure_e2e_candidate(
    email: str = DEFAULT_EMAIL,
    password: str = DEFAULT_PASSWORD,
    *,
    first_name: str = "E2E",
    last_name: str = "R2",
) -> User:
    engine = create_engine(str(settings.DATABASE_URL))
    normalized = email.strip().lower()

    with Session(engine) as db:
        user = db.scalar(select(User).where(User.email == normalized))
        if user is None:
            user = User(
                email=normalized,
                password_hash=hash_password(password),
                first_name=first_name,
                last_name=last_name,
                is_verified=True,
                is_active=True,
                is_admin=False,
            )
            db.add(user)
            db.flush()
            created = True
        else:
            created = False
            user.password_hash = hash_password(password)
            user.first_name = first_name
            user.last_name = last_name
            user.is_verified = True
            user.is_active = True
            user.is_admin = False

        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
        if profile is None:
            db.add(UserProfile(user_id=user.id, phone="9876543210"))
        elif not profile.phone:
            profile.phone = "9876543210"

        search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == user.id))
        if search is None:
            db.add(
                SearchConfig(
                    user_id=user.id,
                    keywords=["Software Engineer"],
                    location="Remote",
                    easy_apply_only=True,
                )
            )
        elif not search.keywords:
            search.keywords = ["Software Engineer"]
            search.location = search.location or "Remote"

        prefs = db.scalar(select(ApplicationPreferences).where(ApplicationPreferences.user_id == user.id))
        if prefs is None:
            db.add(ApplicationPreferences(user_id=user.id))

        db.commit()
        db.refresh(user)

    db_label = settings.DATABASE_URL.split("://", 1)[0] if "://" in settings.DATABASE_URL else "database"
    action = "Created" if created else "Updated"
    print(f"{action} verified E2E candidate: {normalized}")
    print(f"Database driver: {db_label}")
    print("Onboarding: search preferences configured (configured=true).")
    return user


if __name__ == "__main__":
    ensure_e2e_candidate()