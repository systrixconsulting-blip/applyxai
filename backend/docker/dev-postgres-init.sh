#!/bin/sh
# Create isolated applyxainew_test role + database for W0-05 / DEF-005.
# Mounted into postgres:16 as /docker-entrypoint-initdb.d/01-init-dev-and-test.sh
set -eu

case "$POSTGRES_PASSWORD" in
  ""|REPLACE_*|applyxai)
    echo "Refusing insecure dev database password" >&2
    exit 1
    ;;
esac

case "$TEST_DB_PASSWORD" in
  ""|REPLACE_*|applyxai)
    echo "Refusing insecure test database password" >&2
    exit 1
    ;;
esac

# Escape single quotes for SQL string literals.
sql_escape() {
  printf '%s' "$1" | sed "s/'/''/g"
}

TEST_USER_SQL=$(sql_escape "$TEST_DB_USER")
TEST_PW_SQL=$(sql_escape "$TEST_DB_PASSWORD")
TEST_DB_SQL=$(sql_escape "$TEST_DB_NAME")

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '${TEST_USER_SQL}') THEN
    EXECUTE format(
      'CREATE ROLE %I LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT',
      '${TEST_USER_SQL}',
      '${TEST_PW_SQL}'
    );
  END IF;
END
\$\$;
EOSQL

EXISTS=$(psql -tAc "SELECT 1 FROM pg_database WHERE datname = '${TEST_DB_SQL}'" --username "$POSTGRES_USER" --dbname postgres)
if [ "$EXISTS" != "1" ]; then
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<EOSQL
CREATE DATABASE "${TEST_DB_SQL}" OWNER "${TEST_USER_SQL}";
EOSQL
fi

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$TEST_DB_NAME" <<EOSQL
REVOKE ALL ON DATABASE "${TEST_DB_SQL}" FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT ALL PRIVILEGES ON DATABASE "${TEST_DB_SQL}" TO "${TEST_USER_SQL}";
GRANT ALL ON SCHEMA public TO "${TEST_USER_SQL}";
ALTER SCHEMA public OWNER TO "${TEST_USER_SQL}";
EOSQL
