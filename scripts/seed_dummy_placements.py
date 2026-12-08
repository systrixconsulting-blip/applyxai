"""Seed dummy placement records for the ABC Coaching campus.

Writes the three site_placement_* setting slots so the Placement Report
and the public campus page show sample data. Safe to re-run; existing
non-empty slots are left untouched unless --force is passed.
"""

import argparse
import sys

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models import Institute, InstituteDomain

DUMMY = [
    {"role": "Frontend Engineer", "company": "TechNova Solutions", "student": "Asha Kulkarni", "year": "2025"},
    {"role": "Backend Developer", "company": "DataBridge Systems", "student": "Rahul Verma", "year": "2025"},
    {"role": "Data Analyst", "company": "CloudVista IT", "student": "Priya Sharma", "year": "2024"},
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--hostname", default="abc-coaching.applyxai.test")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        domain = db.scalar(select(InstituteDomain).where(InstituteDomain.hostname == args.hostname))
        if domain is None:
            print(f"no campus found for hostname {args.hostname}")
            return 1
        institute = db.get(Institute, domain.institute_id)
        if institute is None:
            print(f"domain {args.hostname} has no institute")
            return 1

        settings = dict(institute.settings or {})
        changed = []
        for n, row in enumerate(DUMMY, start=1):
            for field, value in row.items():
                key = f"site_placement_{n}_{field}"
                if args.force or not str(settings.get(key) or "").strip():
                    if settings.get(key) != value:
                        settings[key] = value
                        changed.append(key)
        institute.settings = settings
        db.commit()
        print(f"campus: {institute.name} ({institute.id})")
        print(f"updated slots/fields: {changed or 'none (already set)'}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
