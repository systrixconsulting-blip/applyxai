"""Start the staging API or worker as a non-root user with file-based secrets."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from backend.docker.staging_secrets import load_application_env


def assert_unprivileged(euid: int) -> None:
    if euid == 0:
        raise SystemExit("application process must not run as root")


def main() -> None:
    assert_unprivileged(os.geteuid())
    secret_dir = Path(os.environ.get("STAGING_SECRET_DIR", "/run/secrets"))
    os.environ.update(load_application_env(secret_dir))
    command = sys.argv[1:]
    if not command:
        raise SystemExit("staging entrypoint requires a command")
    os.execvp(command[0], command)


if __name__ == "__main__":
    main()
