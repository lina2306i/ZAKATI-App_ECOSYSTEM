-- Read-only BI role for Metabase (Sprint 13)
-- Usage: psql -v metabase_ro_password="'<SECRET>'" -f scripts/bi_setup.sql
-- Never hardcode passwords in the repository.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'metabase_ro') THEN
        EXECUTE format('CREATE ROLE metabase_ro LOGIN PASSWORD %L', :'metabase_ro_password');
    END IF;
END
$$;

REVOKE ALL ON SCHEMA public FROM metabase_ro;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM metabase_ro;

CREATE SCHEMA IF NOT EXISTS bi;
CREATE SCHEMA IF NOT EXISTS bi_synth;

GRANT USAGE ON SCHEMA bi TO metabase_ro;
GRANT USAGE ON SCHEMA bi_synth TO metabase_ro;

GRANT SELECT ON ALL TABLES IN SCHEMA bi TO metabase_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA bi_synth TO metabase_ro;

ALTER DEFAULT PRIVILEGES IN SCHEMA bi GRANT SELECT ON TABLES TO metabase_ro;
ALTER DEFAULT PRIVILEGES IN SCHEMA bi_synth GRANT SELECT ON TABLES TO metabase_ro;
