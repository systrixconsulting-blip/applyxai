"""Bulk HR profiling has been disabled.

Admins should open each company page and use "Run company profiling" there.
"""

from __future__ import annotations

import sys


def main() -> int:
    print(
        "Bulk HR profiling is disabled.\n"
        "Open a company under /admin/companies/... and use Run company profiling.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
