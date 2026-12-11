"""Delete pending directory companies that have no http(s) website."""
from __future__ import annotations

from backend.app.core.database import SessionLocal
from backend.app.services import admin_service


def main() -> None:
    with SessionLocal() as db:
        result = admin_service.maintain_pending_companies(
            db,
            purge_incomplete=True,
            enrich=False,
            enrich_limit=1,
            force_enrich=False,
        )
        db.commit()
        print(result.get("message") or result)
        print(f"scanned={result.get('scanned')}")
        print(f"backfilled={result.get('backfilled_websites')}")
        print(f"purged={result.get('purged')}")
        samples = result.get("purged_samples") or []
        if samples:
            print("samples:")
            for name in samples:
                print(f"  - {name}")


if __name__ == "__main__":
    main()
