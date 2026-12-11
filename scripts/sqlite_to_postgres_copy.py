#!/usr/bin/env python3
"""Copy all rows from a SQLite DB into Postgres (schema must already exist via alembic)."""
from __future__ import annotations

import argparse
import json
import re
import sys
import uuid

from sqlalchemy import MetaData, create_engine, inspect, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Engine


SKIP_TABLES = {"alembic_version", "sqlite_sequence"}
UUID_RE = re.compile(r"^[0-9a-fA-F]{32}$")
UUID_DASH_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def _convert(value):
    if isinstance(value, memoryview):
        return bytes(value)
    if isinstance(value, uuid.UUID):
        return value
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        s = value.strip()
        if UUID_DASH_RE.match(s):
            return uuid.UUID(s)
        if UUID_RE.match(s):
            return uuid.UUID(s)
        if (s.startswith("{") and s.endswith("}")) or (s.startswith("[") and s.endswith("]")):
            try:
                return json.loads(s)
            except Exception:
                return value
    return value


def _ordered_tables(engine: Engine) -> list[str]:
    insp = inspect(engine)
    names = [t for t in insp.get_table_names() if t not in SKIP_TABLES]
    meta = MetaData()
    meta.reflect(bind=engine, only=names)
    return [t.name for t in meta.sorted_tables]


def copy_all(sqlite_url: str, postgres_url: str, *, truncate: bool = True) -> dict:
    src = create_engine(sqlite_url)
    dst = create_engine(postgres_url)
    report: dict = {"tables": {}, "errors": []}

    tables = _ordered_tables(src)
    dst_tables = set(inspect(dst).get_table_names())

    if truncate:
        with dst.begin() as conn:
            present = [n for n in reversed(tables) if n in dst_tables]
            if present:
                quoted = ", ".join(f'"{n}"' for n in present)
                conn.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))
            print(f"truncated {len(present)} tables", flush=True)

    # Disable FK/trigger enforcement for the import session (requires superuser).
    with dst.connect() as conn:
        conn.execute(text("SET session_replication_role = replica"))
        conn.commit()

    src_meta = MetaData()
    src_meta.reflect(bind=src, only=tables)
    dst_meta = MetaData()
    dst_meta.reflect(bind=dst, only=[t for t in tables if t in dst_tables])

    with src.connect() as sconn:
        for name in tables:
            if name not in dst_meta.tables:
                report["errors"].append(f"missing on postgres: {name}")
                continue
            src_table = src_meta.tables[name]
            dst_table = dst_meta.tables[name]
            rows = list(sconn.execute(src_table.select()).mappings())
            if not rows:
                report["tables"][name] = 0
                print(f"{name}: 0", flush=True)
                continue
            cols = {c.name for c in dst_table.columns}
            payload = []
            for row in rows:
                item = {}
                for k, v in dict(row).items():
                    if k not in cols:
                        continue
                    item[k] = _convert(v)
                payload.append(item)
            written = 0
            batch = 200
            with dst.begin() as dconn:
                dconn.execute(text("SET LOCAL session_replication_role = replica"))
                for i in range(0, len(payload), batch):
                    chunk = payload[i : i + batch]
                    try:
                        dconn.execute(pg_insert(dst_table).values(chunk).on_conflict_do_nothing())
                        written += len(chunk)
                    except Exception:
                        for row in chunk:
                            try:
                                dconn.execute(pg_insert(dst_table).values(row).on_conflict_do_nothing())
                                written += 1
                            except Exception as row_exc:  # noqa: BLE001
                                report["errors"].append(f"{name}: {row_exc}")
            report["tables"][name] = written
            print(f"{name}: {written}", flush=True)

    with dst.connect() as conn:
        conn.execute(text("SET session_replication_role = origin"))
        conn.commit()

    return report


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--sqlite", required=True)
    p.add_argument("--postgres", required=True)
    p.add_argument("--no-truncate", action="store_true")
    args = p.parse_args()
    sqlite_url = args.sqlite
    if not sqlite_url.startswith("sqlite:"):
        sqlite_url = "sqlite:///" + sqlite_url.replace("\\", "/")
    report = copy_all(sqlite_url, args.postgres, truncate=not args.no_truncate)
    nonempty = {k: v for k, v in report["tables"].items() if v}
    print(
        json.dumps(
            {
                "copied_tables": len(nonempty),
                "rows": sum(nonempty.values()),
                "error_count": len(report["errors"]),
                "errors": report["errors"][:20],
                "tables": nonempty,
            },
            indent=2,
        ),
        flush=True,
    )
    return 0 if nonempty else 1


if __name__ == "__main__":
    sys.exit(main())
