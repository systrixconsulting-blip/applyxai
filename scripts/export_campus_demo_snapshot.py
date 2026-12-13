"""Export a live campus into the committed dummy-data snapshot.

Example (on the app host, with .env loaded):

  python scripts/export_campus_demo_snapshot.py --email someone@example.com

Default email can be set with DEMO_TEMPLATE_INSTITUTE_EMAIL.
Never shows the source account in the product UI — this is ops-only.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models.enums import InstituteMemberRole
from backend.app.models.institute import Institute, InstituteMember
from backend.app.models.user import User
from backend.app.services.campus_demo_snapshot import export_institute_snapshot, write_snapshot_file


def _resolve_institute(db, email: str) -> Institute:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if user is None:
        raise SystemExit(f"User not found: {email}")
    members = list(db.scalars(select(InstituteMember).where(InstituteMember.user_id == user.id)).all())
    if not members:
        raise SystemExit(f"No institute membership for {email}")
    admin = next((m for m in members if m.role == InstituteMemberRole.ADMIN), members[0])
    institute = db.get(Institute, admin.institute_id)
    if institute is None:
        raise SystemExit(f"Institute missing for {email}")
    return institute


def main() -> None:
    parser = argparse.ArgumentParser(description="Export campus dummy-data snapshot")
    parser.add_argument(
        "--email",
        default=(os.environ.get("DEMO_TEMPLATE_INSTITUTE_EMAIL") or "").strip(),
        help="Owner email of the template campus to export",
    )
    parser.add_argument(
        "--out",
        default="",
        help="Output path (default: backend/app/data/campus_demo_snapshot.json)",
    )
    args = parser.parse_args()
    if not args.email:
        raise SystemExit("Pass --email or set DEMO_TEMPLATE_INSTITUTE_EMAIL")

    out = Path(args.out) if args.out else None
    db = SessionLocal()
    try:
        institute = _resolve_institute(db, args.email)
        snapshot = export_institute_snapshot(db, institute)
        path = write_snapshot_file(snapshot, out)
    finally:
        db.close()

    tables = snapshot.get("tables") or {}
    print(f"Exported dummy snapshot from campus '{institute.name}'")
    print(f"  path: {path}")
    for key, rows in tables.items():
        print(f"  {key}: {len(rows)}")


if __name__ == "__main__":
    main()
