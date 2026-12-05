-- Phase 0: database and roles. Run once as the postgres superuser via scripts/setup_db.ps1,
-- which passes the two passwords from .env as psql variables :owner_pw and :agent_pw.
-- Safe to re-run: it creates what is missing and resets the passwords.

\set ON_ERROR_STOP on

-- Roles ---------------------------------------------------------------------
SELECT 'CREATE ROLE shop_owner LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'shop_owner') \gexec
SELECT 'CREATE ROLE agent_ro LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'agent_ro') \gexec

ALTER ROLE shop_owner WITH LOGIN PASSWORD :'owner_pw';
ALTER ROLE agent_ro   WITH LOGIN PASSWORD :'agent_pw'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION CONNECTION LIMIT 5;

-- Server-side guards for the agent, independent of anything the Python code does.
ALTER ROLE agent_ro SET default_transaction_read_only = on;
ALTER ROLE agent_ro SET statement_timeout = '5s';
ALTER ROLE agent_ro SET idle_in_transaction_session_timeout = '30s';
ALTER ROLE agent_ro SET search_path = shop;

-- Database ------------------------------------------------------------------
SELECT 'CREATE DATABASE shopdb OWNER shop_owner ENCODING ''UTF8'''
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'shopdb') \gexec

\connect shopdb

REVOKE ALL ON DATABASE shopdb FROM PUBLIC;
GRANT CONNECT ON DATABASE shopdb TO shop_owner, agent_ro;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- All business tables live in schema "shop" (created by db/01_schema.sql in Milestone 1).
CREATE SCHEMA IF NOT EXISTS shop AUTHORIZATION shop_owner;
GRANT USAGE ON SCHEMA shop TO agent_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA shop TO agent_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE shop_owner IN SCHEMA shop
    GRANT SELECT ON TABLES TO agent_ro;

\echo 'shopdb, shop_owner and agent_ro are ready.'
