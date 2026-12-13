-- Runs once when the postgres container is first created.
-- Creates a dedicated user and database for the dbms agent
-- so the app never connects as the postgres superuser.

CREATE USER dbms_agent WITH PASSWORD 'dbms_agent_pass';
CREATE DATABASE dbms_agent OWNER dbms_agent;
GRANT ALL PRIVILEGES ON DATABASE dbms_agent TO dbms_agent;

\connect dbms_agent

CREATE TABLE IF NOT EXISTS notes (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    thread_id   TEXT NOT NULL,
    subject     TEXT NOT NULL,
    title       TEXT NOT NULL,
    content     TEXT NOT NULL,
    created_at  TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS notes_thread_id_idx ON notes (thread_id);
CREATE INDEX IF NOT EXISTS notes_subject_idx   ON notes (subject);
CREATE INDEX IF NOT EXISTS notes_created_at_idx ON notes (created_at);

GRANT ALL PRIVILEGES ON TABLE notes TO dbms_agent;
