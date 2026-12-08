#!/usr/bin/env python
"""Train learned-1 job ranker from applications, dismissals, and match bootstrap labels.

Usage (from repo root):
  python scripts/train_job_ranker.py
  python scripts/train_job_ranker.py --out storage/models/job_ranker_v1
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description="Train ApplyX learned-1 job ranker")
    parser.add_argument("--out", default="", help="Override JOB_RANKER_MODEL_PATH directory")
    parser.add_argument("--epochs", type=int, default=80)
    args = parser.parse_args()

    from backend.app.core.config import settings
    from backend.app.core.database import SessionLocal
    from backend.app.services import job_ranker_service
    from backend.app.services.ranker_dataset import collect_labelled_rows

    if args.out:
        settings.JOB_RANKER_MODEL_PATH = args.out

    db = SessionLocal()
    try:
        rows = collect_labelled_rows(db)
        print(f"labelled_rows={len(rows)}")
        if len(rows) < 8:
            print("few labels — writing synthetic bootstrap model")
            artifact = job_ranker_service.ensure_bootstrap_model(db)
        else:
            artifact = job_ranker_service.train_logistic(rows, epochs=args.epochs)
            path = job_ranker_service.save_model(artifact)
            print(f"saved={path}")
        print(f"metrics={artifact.get('metrics')}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
