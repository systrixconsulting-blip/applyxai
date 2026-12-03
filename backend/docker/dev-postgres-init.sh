#!/bin/sh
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

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v test_user="$TEST_DB_USER" -v test_pw="$TEST_DB_PASSWORD" <<-'EOSQL'
  DO $$
  BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'test_user') THEN
      EXECUTE format('CREATE ROLE %I LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT', :'test_user', :'test_pw');
    END IF;
  END
  $$;
EOSQL

EXISTS=$(psql -tAc "SELECT 1 FROM pg_database WHERE datname = '${TEST_DB_NAME}'" --username "$POSTGRES_USER" --dbname postgres)
if [ "$EXISTS" != "1" ]; then
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
    -v test_db="$TEST_DB_NAME" -v test_user="$TEST_DB_USER" <<-'EOSQL'
    CREATE DATABASE :"test_db" OWNER :"test_user";
EOSQL
fi

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$TEST_DB_NAME" \
  -v test_db="$TEST_DB_NAME" -v test_user="$TEST_DB_USER" <<-'EOSQL'
  REVOKE ALL ON DATABASE :"test_db" FROM PUBLIC;
  REVOKE ALL ON SCHEMA public FROM PUBLIC;
  GRANT ALL PRIVILEGES ON DATABASE :"test_db" TO :"test_user";
  GRANT ALL ON SCHEMA public TO :"test_user";
EOSQL
