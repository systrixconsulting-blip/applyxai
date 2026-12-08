"""Retry helpers for SQLite 'database is locked' on Windows (multi-writer / long jobs)."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TypeVar

from sqlalchemy.exc import OperationalError, PendingRollbackError
from sqlalchemy.orm import Session

T = TypeVar("T")


def is_sqlite_locked(exc: BaseException) -> bool:
    message = str(getattr(exc, "orig", exc) or exc).lower()
    return "locked" in message or "busy" in message


def commit_with_retry(db: Session, *, attempts: int = 12, base_delay: float = 0.05) -> None:
    """Commit, backing off while SQLite is busy.

    Does not rollback between attempts so pending writes stay queued for the next commit try.
    Rolls back only when all attempts are exhausted.
    """
    delay = base_delay
    last: BaseException | None = None
    for attempt in range(attempts):
        try:
            db.commit()
            return
        except (OperationalError, PendingRollbackError) as exc:
            last = exc
            locked = is_sqlite_locked(exc)
            if not locked or attempt >= attempts - 1:
                try:
                    db.rollback()
                except Exception:
                    pass
                raise
            time.sleep(delay)
            delay = min(delay * 1.7, 2.0)
    if last is not None:
        raise last


def run_write_with_retry(db: Session, work: Callable[[], T], *, attempts: int = 8) -> T:
    """Run a write unit of work and commit; retry the whole unit if SQLite is locked.

    ``work`` must be safe to re-run after ``db.rollback()`` (no irreversible side effects).
    """
    delay = 0.05
    last: OperationalError | None = None
    for attempt in range(attempts):
        try:
            result = work()
            db.commit()
            return result
        except OperationalError as exc:
            last = exc
            try:
                db.rollback()
            except Exception:
                pass
            if not is_sqlite_locked(exc) or attempt == attempts - 1:
                raise
            time.sleep(delay)
            delay = min(delay * 1.8, 1.5)
    if last is not None:
        raise last
    raise RuntimeError("sqlite write retry exhausted")
