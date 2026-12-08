"""
Give every institute that has no platform subdomain one: <institute-name>.<PLATFORM_ZONE>.

New institutes get theirs automatically at registration. Run this once for institutes that
were created before AUTO_INSTITUTE_SUBDOMAIN was turned on. It is safe to run again; an
institute that already has a platform subdomain is left alone.

From the project root:
    python -m backend.provision_subdomains            # create the missing subdomains
    python -m backend.provision_subdomains --dry-run  # only list what would be created
    python -m backend.provision_subdomains --print-hosts  # hosts lines for local .test names
"""

import argparse
import sys

from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.models import DomainType, Institute, InstituteDomain
from backend.app.services import institute_subdomain_service as subdomains


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="list institutes without a subdomain; change nothing")
    parser.add_argument("--print-hosts", action="store_true", help="print hosts-file lines for the current zone and exit")
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        if args.print_hosts:
            for line in subdomains.hosts_lines(db):
                print(line)
            return 0
        print(f"Zone: {settings.PLATFORM_ZONE}   Environment: {settings.APP_ENV}")
        if not args.dry_run:
            # Rename old-zone subdomains first (e.g. applyxai.localhost -> applyxai.test), so an
            # institute is moved, never given a second platform subdomain.
            moved = subdomains.migrate_to_current_zone(db)
            if moved:
                for old, new in moved:
                    print(f"  moved  {old} -> {new}")
            db.flush()
        have = set(db.scalars(
            select(InstituteDomain.institute_id).where(
                InstituteDomain.domain_type == DomainType.PLATFORM_SUBDOMAIN,
                InstituteDomain.removed_at.is_(None),
                InstituteDomain.released_at.is_(None),
                InstituteDomain.hostname.like(f"%.{settings.PLATFORM_ZONE}"),
            )
        ))
        missing = [row for row in db.scalars(select(Institute).order_by(Institute.created_at)) if row.id not in have]
        print(f"{len(missing)} institute(s) without a platform subdomain.")
        if args.dry_run:
            for row in missing:
                print(f"  would create  {subdomains.slugify(row.name)}.{settings.PLATFORM_ZONE}   <- {row.name}")
            db.rollback()
            return 0
        if not settings.AUTO_INSTITUTE_SUBDOMAIN:
            print("AUTO_INSTITUTE_SUBDOMAIN is false. Set it to true in .env first.", file=sys.stderr)
            db.rollback()
            return 1
        created = subdomains.backfill(db)  # its own migrate is now a no-op
        db.commit()
        for domain in created:
            state = "serving" if domain.is_active else "pending (not serving yet)"
            print(f"  created  {domain.hostname}   [{state}]")
        print(f"Created {len(created)} subdomain(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
