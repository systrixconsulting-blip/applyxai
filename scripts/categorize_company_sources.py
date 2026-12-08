"""Backfill company_standard (MNC/MSME/Startup) + industry on company career sources.

Uses:
  - Known MNC name/domain lists
  - CompanyAiReview.company_type when available
  - Existing settings/directory industry text (normalized)

Usage:
  venv\\Scripts\\python scripts\\categorize_company_sources.py
  venv\\Scripts\\python scripts\\categorize_company_sources.py --dry-run
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.core.sqlite_retry import commit_with_retry
from backend.app.models import CompanyAiReview, JobSource
from backend.app.models.company_directory import CompanyDirectoryProfile
from backend.app.services import company_classification, job_discovery
from backend.app.services.job_discovery import company_key


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        rows = [
            r
            for r in db.execute(select(JobSource)).scalars().all()
            if job_discovery.source_kind(r) == "company_career"
        ]
        if args.limit:
            rows = rows[: args.limit]

        reviews = {
            r.company_key: r
            for r in db.execute(select(CompanyAiReview)).scalars().all()
        }
        directories = {
            p.company_key: p
            for p in db.execute(select(CompanyDirectoryProfile)).scalars().all()
        }

        print(f"categorizing {len(rows)} company career sources…", flush=True)
        std_counts: Counter[str] = Counter()
        ind_counts: Counter[str] = Counter()
        pending = 0
        samples: list[str] = []

        for row in rows:
            employer = company_classification.employer_display_name(row.name or "")
            ck = company_key(employer)
            review = reviews.get(ck)
            profile = directories.get(ck)
            ai_type = (review.company_type if review else "") or ""
            dir_industry = (profile.industry if profile else "") or ""
            result = company_classification.classify_job_source_row(
                row,
                ai_company_type=ai_type,
                directory_industry=dir_industry,
            )
            std_counts[result["company_standard"]] += 1
            ind_counts[result["industry"]] += 1
            if len(samples) < 12:
                samples.append(
                    f"  {result['company_standard_label']:7} | {result['industry_label'][:28]:28} | {employer}"
                )

            if args.dry_run:
                continue

            company_classification.apply_classification(row, result)
            # Keep directory industry in sync with normalized label when profile exists.
            if profile is not None and result["industry_label"]:
                if (profile.industry or "").strip() != result["industry_label"]:
                    profile.industry = result["industry_label"][:255]
            pending += 1
            if pending >= 80:
                commit_with_retry(db, attempts=20, base_delay=0.05)
                pending = 0

        if pending and not args.dry_run:
            commit_with_retry(db, attempts=20, base_delay=0.05)

        print("samples:", flush=True)
        for line in samples:
            print(line, flush=True)
        print("company_standard:", flush=True)
        for key, count in std_counts.most_common():
            print(f"  {company_classification.company_standard_label(key)}: {count}", flush=True)
        print("industry:", flush=True)
        for key, count in ind_counts.most_common():
            print(f"  {company_classification.industry_label(key)}: {count}", flush=True)
        if args.dry_run:
            print("dry-run — nothing written")
        else:
            print("done — classifications saved on job sources")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
