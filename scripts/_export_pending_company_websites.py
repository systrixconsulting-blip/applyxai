"""Export websites for all Pending (unverified career-source) companies."""
from __future__ import annotations

import csv
from pathlib import Path

from backend.app.core.database import SessionLocal
from backend.app.core.pagination import PageParams
from backend.app.services import admin_service

OUT = Path(__file__).resolve().parents[1] / "storage" / "pending_company_websites.csv"


def main() -> None:
    with SessionLocal() as db:
        listed = admin_service.list_companies(
            db,
            PageParams(page=1, page_size=50_000),
            status="pending",
            sort="company",
        )
        items = listed.get("items") or []
        counts = listed.get("counts") or {}
        rows: list[dict[str, str]] = []
        for item in items:
            website = str(item.get("website") or "").strip()
            if not website:
                continue
            rows.append({
                "company": str(item.get("company") or "").strip(),
                "website": website,
            })
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with OUT.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=["company", "website"])
            writer.writeheader()
            writer.writerows(rows)
        print(f"pending_total={counts.get('pending', len(items))}")
        print(f"with_website={len(rows)}")
        print(f"without_website={max(0, len(items) - len(rows))}")
        print(f"wrote={OUT}")


if __name__ == "__main__":
    main()
