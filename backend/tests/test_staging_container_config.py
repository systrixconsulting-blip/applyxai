import json
import os
import secrets
import shutil
import subprocess
from pathlib import Path

import pytest

from backend.docker.staging_entrypoint import assert_unprivileged
from backend.docker.staging_secrets import SecretRejected, database_url, load_application_env, redis_url
from backend.docker.worker_healthcheck import evaluate, ping_command, run_check

ROOT = Path(__file__).resolve().parents[2]
SECRET_NAMES = (
    "postgres_password",
    "redis_password",
    "secret_key",
    "jwt_secret",
    "payment_key_id",
    "payment_secret",
    "payment_webhook_secret",
)


def _write(directory: Path, name: str, value: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_bytes(value.encode("utf-8"))


def _valid_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "secrets"
    values = {
        "postgres_password": "db-pass/word:part@1",
        "redis_password": "redis-pass/word:part@2",
        "secret_key": "a" * 32,
        "jwt_secret": "b" * 32,
        "payment_key_id": "pay-key-1",
        "payment_secret": "pay-secret-1",
        "payment_webhook_secret": "pay-hook-1",
    }
    for name, value in values.items():
        _write(directory, name, value + "\n")
    return directory


def test_reserved_url_characters_are_encoded_and_credentials_stay_separate(tmp_path):
    env = load_application_env(_valid_dir(tmp_path))
    assert env["DATABASE_URL"] == database_url("applyxai_staging", "db-pass/word:part@1", "applyxai_staging")
    assert "db-pass/word" not in env["DATABASE_URL"]
    assert env["REDIS_URL"] == redis_url("redis-pass/word:part@2", 0)
    assert env["RATE_LIMIT_STORAGE_URL"] == redis_url("redis-pass/word:part@2", 1)
    assert "POSTGRES_PASSWORD" not in env
    assert "REDIS_PASSWORD" not in env
    assert env["DATABASE_URL"] != env["REDIS_URL"]


@pytest.mark.parametrize(
    "name,value",
    [
        ("postgres_password", ""),
        ("postgres_password", "REPLACE_WITH_DATABASE_PASSWORD"),
        ("postgres_password", "applyxai"),
        ("secret_key", "dev-secret-key-at-least-32-chars-long"),
        ("jwt_secret", "dev-jwt-secret-at-least-32-chars-long"),
        ("redis_password", "bad password"),
        ("secret_key", "short-key"),
    ],
)
def test_placeholder_and_development_secrets_are_rejected(tmp_path, name, value):
    directory = _valid_dir(tmp_path)
    _write(directory, name, value)
    with pytest.raises(SecretRejected) as raised:
        load_application_env(directory)
    if value:
        assert value not in str(raised.value)
    assert "refusing insecure staging secret" in str(raised.value)


def test_identical_database_and_redis_secrets_are_rejected(tmp_path):
    directory = _valid_dir(tmp_path)
    _write(directory, "redis_password", "db-pass/word:part@1")
    with pytest.raises(SecretRejected, match="must be different"):
        load_application_env(directory)


def test_missing_secret_file_is_rejected(tmp_path):
    directory = _valid_dir(tmp_path)
    (directory / "jwt_secret").unlink()
    with pytest.raises(SecretRejected, match="missing"):
        load_application_env(directory)


def test_root_entrypoint_is_refused():
    with pytest.raises(SystemExit, match="must not run as root"):
        assert_unprivileged(0)
    assert_unprivileged(10001)


def test_worker_health_distinguishes_process_broker_and_timeout():
    assert evaluate(process_present=True, ping_code=0) == 0
    assert evaluate(process_present=False, ping_code=0) == 1
    assert evaluate(process_present=True, ping_code=1) == 2
    assert "--timeout" in ping_command()
    assert "5" in ping_command()

    def _explode():
        raise subprocess.TimeoutExpired(ping_command(), 5)

    assert run_check(lambda: True, _explode) == 2
    assert run_check(lambda: False, lambda: 0) == 1


def test_shell_scripts_do_not_pass_passwords_as_arguments():
    for name in ("postgres-entrypoint.sh", "redis-entrypoint.sh", "redis-healthcheck.sh"):
        text = (ROOT / "backend" / "docker" / name).read_text(encoding="utf-8")
        assert "\r" not in text
        assert "--requirepass" not in text
        assert "-a " not in text
        assert "REPLACE_*" in text or name == "redis-healthcheck.sh"


def test_secret_files_are_gitignored(tmp_path):
    secret_dir = ROOT / "deploy" / "secrets"
    secret_dir.mkdir(parents=True, exist_ok=True)
    target = secret_dir / "postgres_password"
    target.write_text("ignored-local-value\n", encoding="utf-8")
    try:
        completed = subprocess.run(
            ["git", "check-ignore", "-q", "deploy/secrets/postgres_password"],
            cwd=ROOT,
            check=False,
        )
        assert completed.returncode == 0
    finally:
        target.unlink(missing_ok=True)


def _require_docker_validation() -> bool:
    return os.environ.get("REQUIRE_DOCKER_VALIDATION", "").strip().lower() in {"1", "true", "yes", "on"}


def _ensure_docker_compose() -> str:
    mandatory = _require_docker_validation()
    docker_bin = shutil.which("docker")
    if not docker_bin:
        message = "docker CLI is not installed"
        if mandatory:
            pytest.fail(f"{message} (mandatory under REQUIRE_DOCKER_VALIDATION)")
        pytest.skip(f"{message}; set REQUIRE_DOCKER_VALIDATION=1 to fail instead of skipping")
    probe = subprocess.run(
        [docker_bin, "compose", "version"],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if probe.returncode != 0:
        detail = (probe.stderr or probe.stdout or f"exit {probe.returncode}").strip()
        message = f"docker compose is not available: {detail}"
        if mandatory:
            pytest.fail(f"{message} (mandatory under REQUIRE_DOCKER_VALIDATION)")
        pytest.skip(message)
    return docker_bin


def test_docker_check_skips_locally_when_cli_missing_and_fails_when_mandatory(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    monkeypatch.delenv("REQUIRE_DOCKER_VALIDATION", raising=False)
    with pytest.raises(pytest.skip.Exception, match="docker CLI is not installed"):
        _ensure_docker_compose()

    monkeypatch.setenv("REQUIRE_DOCKER_VALIDATION", "1")
    with pytest.raises(pytest.fail.Exception, match="mandatory under REQUIRE_DOCKER_VALIDATION"):
        _ensure_docker_compose()


def test_docker_check_handles_missing_compose_plugin(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/docker")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 1, "", "docker: 'compose' is not a docker command."),
    )
    monkeypatch.delenv("REQUIRE_DOCKER_VALIDATION", raising=False)
    with pytest.raises(pytest.skip.Exception, match="docker compose is not available"):
        _ensure_docker_compose()

    monkeypatch.setenv("REQUIRE_DOCKER_VALIDATION", "true")
    with pytest.raises(pytest.fail.Exception, match="mandatory under REQUIRE_DOCKER_VALIDATION"):
        _ensure_docker_compose()


def test_compose_config_defect_fails_and_is_never_skipped(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/docker")

    def _fake_run(cmd, *args, **kwargs):
        if cmd[1:3] == ["compose", "version"]:
            return subprocess.CompletedProcess(cmd, 0, "Docker Compose version v2.29.0", "")
        return subprocess.CompletedProcess(cmd, 1, "", "invalid compose configuration")

    monkeypatch.setattr(subprocess, "run", _fake_run)
    with pytest.raises(AssertionError, match="invalid compose configuration"):
        test_rendered_compose_config_hides_secret_values_and_internal_ports()


def test_rendered_compose_config_hides_secret_values_and_internal_ports():
    docker_bin = _ensure_docker_compose()
    secret_dir = ROOT / "deploy" / "secrets"
    secret_dir.mkdir(parents=True, exist_ok=True)
    canaries = {name: secrets.token_hex(16) for name in SECRET_NAMES}
    canaries["redis_password"] = secrets.token_hex(16)
    paths = []
    try:
        for name, value in canaries.items():
            path = secret_dir / name
            path.write_text(value, encoding="utf-8")
            paths.append(path)
        quiet = subprocess.run(
            [docker_bin, "compose", "-f", "docker-compose.staging.yml", "config", "--quiet"],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        rendered = subprocess.run(
            [docker_bin, "compose", "-f", "docker-compose.staging.yml", "config", "--format", "json"],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        combined = quiet.stdout + quiet.stderr + rendered.stdout + rendered.stderr
        for value in canaries.values():
            if value in combined:
                raise AssertionError("rendered compose config contains a secret value")
        assert quiet.returncode == 0, quiet.stderr[-400:]
        assert rendered.returncode == 0, rendered.stderr[-400:]
        config = json.loads(rendered.stdout)
    finally:
        for path in paths:
            path.unlink(missing_ok=True)
    published = []
    for name, service in config["services"].items():
        assert service.get("privileged") is not True
        for port in service.get("ports") or []:
            published.append((name, port.get("host_ip"), str(port.get("published")), port.get("target")))
        if name in {"api", "worker"}:
            assert service.get("user") == "10001:10001"
            assert "ALL" in (service.get("cap_drop") or [])
            assert "healthcheck" in service
        if name in {"postgres", "redis", "clamav", "api", "worker"}:
            assert not service.get("ports")
    assert published == [("nginx", "127.0.0.1", "8088", 80)]
    assert "postgres_password" in config["secrets"]
    assert config["services"]["worker"]["healthcheck"]["test"][-1] == "backend.docker.worker_healthcheck"
