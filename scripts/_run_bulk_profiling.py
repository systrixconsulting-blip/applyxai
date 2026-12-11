"""Queue bulk company profiling for pending companies with websites."""
from __future__ import annotations

from backend.app.core.database import SessionLocal
from backend.app.services import admin_service


def main() -> None:
    with SessionLocal() as db:
        result = admin_service.enrich_companies_bulk(
            db,
            status="pending",
            limit=2000,
            force=False,
        )
        db.commit()
        print(result.get("message") or result)
        print(f"queued={result.get('queued')}")
        print(f"scanned={result.get('scanned')}")
        print(f"skipped_ready={result.get('skipped_ready')}")
        print(f"skipped_running={result.get('skipped_running')}")
        print(f"skipped_no_website={result.get('skipped_no_website')}")
        companies = result.get("companies") or []
        if companies:
            print("sample:")
            for name in companies[:15]:
                print(f"  - {name}")


if __name__ == "__main__":
    main()
