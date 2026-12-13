-- Roles and schema for a hosted Supabase database (instead of db/00_setup.sql, which creates
-- its own database). Run once as the "postgres" user in the project's own "postgres" database:
--   psql "<session pooler connection string>" -v owner_pw=... -v agent_pw=... -f db/supabase_setup.sql
-- Then load the data with scripts/rebuild_db.py, pointed at Supabase through the env settings.

\set ON_ERROR_STOP on

SELECT 'CREATE ROLE shop_owner LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'shop_owner') \gexec
SELECT 'CREATE ROLE agent_ro LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'agent_ro') \gexec

ALTER ROLE shop_owner WITH LOGIN PASSWORD :'owner_pw';
ALTER ROLE agent_ro   WITH LOGIN PASSWORD :'agent_pw'
    CONNECTION LIMIT 5;   -- new roles are already non-superuser, no createdb/createrole

-- Server-side guards for the agent, independent of the Python code.
ALTER ROLE agent_ro SET default_transaction_read_only = on;
ALTER ROLE agent_ro SET statement_timeout = '5s';
ALTER ROLE agent_ro SET idle_in_transaction_session_timeout = '30s';
ALTER ROLE agent_ro SET search_path = shop;

GRANT CONNECT ON DATABASE postgres TO shop_owner, agent_ro;
GRANT shop_owner TO CURRENT_USER;   -- PG16+: needed to create a schema owned by shop_owner
CREATE SCHEMA IF NOT EXISTS shop AUTHORIZATION shop_owner;
GRANT USAGE ON SCHEMA shop TO agent_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA shop TO agent_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE shop_owner IN SCHEMA shop GRANT SELECT ON TABLES TO agent_ro;

\echo 'shop_owner and agent_ro are ready.'
