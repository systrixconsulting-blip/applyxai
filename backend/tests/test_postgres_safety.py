"""Unit tests enforcing disposable PostgreSQL isolation (`TEST_POSTGRES_URL`)."""

import pytest

from backend.tests.postgres_safety import validate_test_postgres_url


def test_accepts_dedicated_isolated_test_postgres_url():
    valid = "postgresql+psycopg://applyxainew_test:local-test-pass@127.0.0.1:5435/applyxainew_test"
    assert validate_test_postgres_url(valid) == valid


@pytest.mark.parametrize(
    "bad_url,reason",
    [
        ("postgresql+psycopg://applyxainew_test:pass@127.0.0.1:5434/applyxainew_test", "5434"),
        ("postgresql+psycopg://applyxainew_test:pass@127.0.0.1:5432/applyxainew_test", "5432"),
        ("postgresql+psycopg://applyxainew_test:pass@localhost:5435/applyxainew_test", "host"),
        ("postgresql+psycopg://applyxainew_test:pass@10.0.0.5:5435/applyxainew_test", "host"),
        ("postgresql+psycopg://postgres:pass@127.0.0.1:5435/applyxainew_test", "user"),
        ("postgresql+psycopg://applyxainew_dev:pass@127.0.0.1:5435/applyxainew_test", "user"),
        ("postgresql+psycopg://applyxainew_test:pass@127.0.0.1:5435/applyxainew_dev", "database"),
        ("postgresql+psycopg://applyxainew_test:pass@127.0.0.1:5435/applyxaipro", "database"),
        ("postgresql+psycopg://applyxainew_test:pass@127.0.0.1:5435/applyxai_staging", "database"),
        ("postgresql+psycopg://applyxainew_test:pass@127.0.0.1:5435/postgres", "database"),
        ("postgresql+psycopg://applyxainew_test:REPLACE_WITH_LOCAL_TEST_DB_PASSWORD@127.0.0.1:5435/applyxainew_test", "placeholder"),
        ("sqlite:///storage/applyxai.db", "postgresql"),
    ],
)
def test_rejects_unsafe_postgres_targets(bad_url, reason):
    with pytest.raises(ValueError) as raised:
        validate_test_postgres_url(bad_url)
    assert reason.lower() in str(raised.value).lower()
