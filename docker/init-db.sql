-- Runs once when the postgres container is first created.
-- Creates a dedicated user and database for the dbms agent
-- so the app never connects as the postgres superuser.

CREATE USER dbms_agent WITH PASSWORD 'dbms_agent_pass';
CREATE DATABASE dbms_agent OWNER dbms_agent;
GRANT ALL PRIVILEGES ON DATABASE dbms_agent TO dbms_agent;
