"""Import company lists into Admin → Job sources and Admin → Companies.

Supports:
  - ApplyX career-page Excel (.xlsx)
  - Google Maps business export CSV (name/website/address/…)

Usage (from repo root):
  venv\\Scripts\\python scripts\\import_company_career_sources.py
  venv\\Scripts\\python scripts\\import_company_career_sources.py --companies-only
  venv\\Scripts\\python scripts\\import_company_career_sources.py --path path\\to\\file.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.core.errors import AppError
from backend.app.core.sqlite_retry import commit_with_retry
from backend.app.models import CompanyDirectoryProfile, JobSource
from backend.app.services import company_classification, company_directory_service, job_discovery

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
DEFAULT_XLSX = Path(r"c:\Users\Shiva\Downloads\ApplyX_500_Companies_Career_Pages.xlsx")


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")[:48] or "company"


def _cell_value(cell: ET.Element, shared: list[str]) -> str:
    kind = cell.attrib.get("t")
    if kind == "inlineStr":
        inline = cell.find("m:is", NS)
        if inline is None:
            return ""
        return "".join((node.text or "") for node in inline.findall(".//m:t", NS)).strip()
    value = cell.find("m:v", NS)
    if value is None or value.text is None:
        return ""
    if kind == "s":
        return shared[int(value.text)].strip()
    return str(value.text).strip()


def _col_index(ref: str) -> int:
    letters = "".join(ch for ch in ref if ch.isalpha())
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch.upper()) - 64)
    return n - 1


def read_xlsx_rows(path: Path) -> list[dict[str, str]]:
    with zipfile.ZipFile(path) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            for item in root.findall("m:si", NS):
                shared.append("".join((node.text or "") for node in item.findall(".//m:t", NS)))
        sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        rows = sheet.findall("m:sheetData/m:row", NS)
        if not rows:
            return []
        header_cells = rows[0].findall("m:c", NS)
        headers: list[str] = []
        for cell in header_cells:
            headers.append(_cell_value(cell, shared))
        out: list[dict[str, str]] = []
        for row in rows[1:]:
            values = [""] * max(len(headers), 9)
            for cell in row.findall("m:c", NS):
                ref = cell.attrib.get("r", "")
                idx = _col_index(ref) if ref else 0
                if idx >= len(values):
                    values.extend([""] * (idx + 1 - len(values)))
                values[idx] = _cell_value(cell, shared)
            item = {headers[i] if i < len(headers) and headers[i] else f"col{i}": values[i] for i in range(len(headers))}
            if any(item.values()):
                out.append(item)
        return out


def _truthy(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "y"}


def _maps_city(row: dict[str, str]) -> str:
    raw = (row.get("detailed_address") or "").strip()
    if raw.startswith("{"):
        try:
            data = json.loads(raw)
            city = str(data.get("city") or "").strip()
            if city:
                return city
        except json.JSONDecodeError:
            pass
    address = (row.get("address") or "").strip()
    if "Bengaluru" in address or "Bangalore" in address:
        return "Bengaluru"
    return address[:255]


def normalize_rows(raw_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Map Excel / Google Maps CSV columns onto one internal shape."""
    out: list[dict[str, str]] = []
    for row in raw_rows:
        company = (
            (row.get("Company") or row.get("Company name") or row.get("name") or "")
        ).strip()
        # ApplyX career Excel (sheet 1–500 and 501–1000 variants).
        if (
            row.get("Company")
            or row.get("Company name")
            or row.get("Career page URL")
            or row.get("Career page URL (unverified)")
            or row.get("Corporate website (unverified)")
        ) and (row.get("Company") or row.get("Company name") or row.get("Company ID")):
            if not company:
                continue
            career = (
                row.get("Career page URL")
                or row.get("Career page URL (unverified)")
                or ""
            ).strip()
            corp = (row.get("Corporate website (unverified)") or "").strip()
            cities = (
                row.get("Target city locations (leads)")
                or row.get("Target city (lead)")
                or ""
            ).strip()
            out.append({
                "Company": company,
                "Industry": (row.get("Industry") or "").strip(),
                "Target city locations (leads)": cities,
                "Corporate website (unverified)": corp,
                "Career page URL": career,
                "Career page search link": (
                    row.get("Career page search link") or row.get("Research search link") or ""
                ).strip(),
                "Career URL status": (row.get("Career URL status") or "").strip(),
                "About": (row.get("About") or "").strip(),
            })
            continue
        if _truthy(row.get("is_permanently_closed")):
            continue
        if not company:
            continue
        # Prefer the real business website; Maps sometimes puts a Google Maps place link in `link`.
        website = (row.get("website") or "").strip()
        industry = (row.get("main_category") or "Software company").strip()
        location = _maps_city(row) or "Bengaluru"
        about = (row.get("description") or "").strip()
        # Never invent a Google search URL as the career site — only real company websites.
        out.append({
            "Company": company,
            "Industry": industry,
            "Target city locations (leads)": location,
            "Corporate website (unverified)": website,
            "Career page URL": "",
            "Career page search link": "",
            "Career URL status": "Website from Google Maps" if website else "Research required",
            "About": about,
        })
    return out


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return [{k: (v or "").strip() if isinstance(v, str) else str(v or "") for k, v in row.items()} for row in csv.DictReader(handle)]


def read_rows(path: Path) -> list[dict[str, str]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return normalize_rows(read_csv_rows(path))
    if suffix in {".xlsx", ".xlsm"}:
        return normalize_rows(read_xlsx_rows(path))
    raise ValueError(f"Unsupported file type: {suffix}")


def _is_search_engine(url: str) -> bool:
    return job_discovery.is_search_engine_url(url)


def source_url(row: dict[str, str]) -> str:
    """Real company career / corporate site only — never a Google/Bing results page."""
    for key in ("Career page URL", "Corporate website (unverified)"):
        raw = (row.get(key) or "").strip()
        if not raw:
            continue
        if not raw.lower().startswith(("http://", "https://")):
            raw = f"https://{raw}"
        if raw.startswith(("http://", "https://")) and not _is_search_engine(raw):
            return raw
    return ""


def unique_key(base: str, used: set[str]) -> str:
    key = f"co-{base}"[:64]
    if key not in used:
        used.add(key)
        return key
    for n in range(2, 1000):
        suffix = f"-{n}"
        candidate = f"co-{base}"[: 64 - len(suffix)] + suffix
        if candidate not in used:
            used.add(candidate)
            return candidate
    raise RuntimeError(f"Could not allocate key for {base}")


def _source_display_name(company: str) -> str:
    label = company.strip()
    if not label.lower().endswith(" careers"):
        label = f"{label} careers"
    return label[:120]


def _base_company_name(label: str) -> str:
    text = (label or "").strip()
    if text.lower().endswith(" careers"):
        return text[: -len(" careers")].strip()
    return text


def import_job_sources(path: Path, rows: list[dict[str, str]], *, dry_run: bool = False) -> dict[str, int]:
    stats = {"total": len(rows), "created": 0, "updated": 0, "skipped": 0, "failed": 0}
    used: set[str] = set()
    with SessionLocal() as db:
        existing = {row.key: row for row in db.scalars(select(JobSource)).all()}
        used.update(existing)
        # Prefer stable keys already imported from a previous run of this sheet.
        by_name = {
            _base_company_name(row.name).lower(): row
            for row in existing.values()
            if row.key.startswith("co-")
        }
        for row in rows:
            company = (row.get("Company") or "").strip()
            url = source_url(row)
            if not company or not url:
                stats["skipped"] += 1
                continue
            prior = by_name.get(company.lower())
            key = prior.key if prior is not None else unique_key(_slug(company), used)
            if dry_run:
                stats["created" if key not in existing else "updated"] += 1
                continue
            try:
                source = job_discovery.register_feed(
                    db,
                    key=key,
                    name=_source_display_name(company),
                    feed_url=url,
                    access_method="browser_search",
                )
            except AppError as exc:
                stats["failed"] += 1
                print(f"FAIL source {company}: {exc}", file=sys.stderr)
                continue
            settings = dict(source.settings or {})
            settings.update({
                "industry": (row.get("Industry") or "")[:120],
                "target_cities": (row.get("Target city locations (leads)") or "")[:255],
                "corporate_website": (row.get("Corporate website (unverified)") or "")[:1024],
                "career_url_status": (row.get("Career URL status") or "")[:120],
                "imported_from": path.name,
            })
            source.settings = settings
            classified = company_classification.classify_job_source_row(source)
            company_classification.apply_classification(source, classified)
            if key in existing:
                stats["updated"] += 1
            else:
                stats["created"] += 1
                existing[key] = source
                by_name[company.lower()] = source
        if not dry_run:
            db.commit()
    return stats


def _website(row: dict[str, str]) -> str:
    raw = (row.get("Corporate website (unverified)") or "").strip()
    if not raw:
        return ""
    if not raw.lower().startswith(("http://", "https://")):
        raw = f"https://{raw}"
    return company_directory_service.own_site_from_url(raw) or raw[:512]


def import_companies(
    path: Path,
    rows: list[dict[str, str]],
    *,
    dry_run: bool = False,
    batch_size: int = 50,
) -> dict[str, int]:
    stats = {"total": len(rows), "created": 0, "updated": 0, "skipped": 0, "failed": 0}
    with SessionLocal() as db:
        known = {p.company_key for p in db.scalars(select(CompanyDirectoryProfile))}
        pending = 0
        for index, row in enumerate(rows, start=1):
            company = (row.get("Company") or "").strip()
            if not company:
                stats["skipped"] += 1
                continue
            key = company_directory_service.company_key(company)
            if not key:
                stats["skipped"] += 1
                continue
            if dry_run:
                stats["created" if key not in known else "updated"] += 1
                continue
            try:
                existed = key in known
                website = _website(row)
                location = (row.get("Target city locations (leads)") or "").strip()[:255]
                industry = (row.get("Industry") or "").strip()[:255]
                about = (row.get("About") or "").strip() or f"Imported from {path.name}"
                profile = company_directory_service.record_details(
                    db,
                    company,
                    website=website,
                    location=location,
                    industry=industry,
                    about=about[:2000],
                )
                if profile is None:
                    stats["failed"] += 1
                    continue
                career = (row.get("Career page URL") or website or "").strip()
                if career.startswith(("http://", "https://")):
                    links = list(profile.job_links or [])
                    if not any(str(item.get("url") or "") == career for item in links if isinstance(item, dict)):
                        links.append({"url": career[:1024], "title": "Website" if career == website else "Careers"})
                        profile.job_links = links[:50]
                    pages = list(profile.source_pages or [])
                    if not any(str(item.get("url") or "") == career for item in pages if isinstance(item, dict)):
                        pages.append({"url": career[:1024], "title": "Website" if career == website else "Careers"})
                        profile.source_pages = pages[:30]
                known.add(key)
                stats["updated" if existed else "created"] += 1
                pending += 1
                if pending >= batch_size:
                    commit_with_retry(db, attempts=20, base_delay=0.1)
                    pending = 0
                    if index % 500 == 0 or index == len(rows):
                        print(f"  companies progress {index}/{len(rows)} …", flush=True)
            except Exception as exc:  # noqa: BLE001 - keep importing the rest of the sheet
                stats["failed"] += 1
                print(f"FAIL company {company}: {exc}", file=sys.stderr)
                try:
                    db.rollback()
                except Exception:
                    pass
                pending = 0
        if not dry_run and pending:
            commit_with_retry(db, attempts=20, base_delay=0.1)
    return stats


def _print_stats(label: str, stats: dict[str, int]) -> None:
    print(
        f"{label}: {stats['total']} rows · created {stats['created']} · "
        f"updated {stats['updated']} · skipped {stats['skipped']} · failed {stats['failed']}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import company career pages into job sources and/or companies")
    parser.add_argument("--path", type=Path, default=DEFAULT_XLSX)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--sources-only", action="store_true", help="Only import Admin → Job sources")
    parser.add_argument("--companies-only", action="store_true", help="Only import Admin → Companies")
    args = parser.parse_args(argv)
    if args.sources_only and args.companies_only:
        print("Choose at most one of --sources-only / --companies-only", file=sys.stderr)
        return 1
    if not args.path.is_file():
        print(f"File not found: {args.path}", file=sys.stderr)
        return 1
    try:
        rows = read_rows(args.path)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"Loaded {len(rows)} companies from {args.path.name}")
    do_sources = not args.companies_only
    do_companies = not args.sources_only
    failed = 0
    if do_sources:
        stats = import_job_sources(args.path, rows, dry_run=args.dry_run)
        _print_stats("Job sources" + (" (dry run)" if args.dry_run else ""), stats)
        failed += stats["failed"]
    if do_companies:
        stats = import_companies(args.path, rows, dry_run=args.dry_run)
        _print_stats("Companies" + (" (dry run)" if args.dry_run else ""), stats)
        failed += stats["failed"]
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
