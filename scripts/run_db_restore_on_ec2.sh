#!/usr/bin/env bash
set -eu
cd /home/ubuntu/applyxai
sudo systemctl stop applyxai-backend applyxai-celery

# Import as postgres superuser so session_replication_role can disable FK checks.
PGURL='postgresql+psycopg:///applyxai?host=/var/run/postgresql'
sudo -u postgres ./venv/bin/python scripts/sqlite_to_postgres_copy.py \
  --sqlite /tmp/applyxai-local.db \
  --postgres "$PGURL"

# Ownership back to app role for future writes.
sudo -u postgres psql -d applyxai -v ON_ERROR_STOP=1 <<'SQL'
DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE format('ALTER TABLE public.%I OWNER TO applyxai', r.tablename);
  END LOOP;
  FOR r IN SELECT sequence_name FROM information_schema.sequences WHERE sequence_schema = 'public' LOOP
    EXECUTE format('ALTER SEQUENCE public.%I OWNER TO applyxai', r.sequence_name);
  END LOOP;
END$$;
GRANT ALL ON ALL TABLES IN SCHEMA public TO applyxai;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO applyxai;
SQL

sudo systemctl start applyxai-backend
sleep 3
sudo systemctl start applyxai-celery
sudo systemctl is-active applyxai-backend applyxai-celery
curl -sS -o /dev/null -w "health=%{http_code}\n" http://127.0.0.1:8000/api/health

# Spot-check key tables
sudo -u postgres psql -d applyxai -c "SELECT 'users' AS t, count(*) FROM users UNION ALL SELECT 'job_sources', count(*) FROM job_sources UNION ALL SELECT 'company_directory_profiles', count(*) FROM company_directory_profiles UNION ALL SELECT 'jobs', count(*) FROM jobs UNION ALL SELECT 'resumes', count(*) FROM resumes;"

rm -f /tmp/applyxai-local.db
echo RESTORE_DONE
