"""
Database MCP tools — PostgreSQL schema introspection and human-approved mutations.
Read operations use the read-only IAM role.
Write operations use the write IAM role and require prior human approval.
"""

import psycopg2
from apps.mcp_server.config import DENY_LIST


def query_database_schema(pg_config: dict, table_name: str = "") -> dict:
    """
    Return schema information from the connected PostgreSQL database.
    If table_name is provided, returns columns and types for that table.
    Otherwise returns all public table names.
    """
    conn = None
    try:
        conn = psycopg2.connect(**pg_config)
        conn.autocommit = True
        cur = conn.cursor()

        if table_name:
            cur.execute(
                """
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = %s
                ORDER BY ordinal_position
                """,
                (table_name,),
            )
            rows = cur.fetchall()
            return {
                "table": table_name,
                "columns": [
                    {"name": r[0], "type": r[1], "nullable": r[2]} for r in rows
                ],
            }

        cur.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
        )
        return {"tables": [r[0] for r in cur.fetchall()]}

    finally:
        if conn:
            conn.close()


def execute_database_change(pg_config: dict, sql: str) -> dict:
    """
    Execute a pre-approved mutating SQL statement.
    The action must not be in DENY_LIST.
    Caller is responsible for ensuring human approval was obtained before calling this.
    """
    # Extract the leading SQL verb for deny-list check
    verb = sql.strip().split()[0].upper() if sql.strip() else ""
    action_key = f"rds:{verb}"
    if action_key in DENY_LIST:
        raise PermissionError(f"Action '{action_key}' is permanently blocked by server policy.")

    conn = None
    try:
        conn = psycopg2.connect(**pg_config)
        conn.autocommit = False
        cur = conn.cursor()
        cur.execute(sql)
        affected = cur.rowcount
        conn.commit()
        return {"status": "ok", "rows_affected": affected}
    except Exception as e:
        if conn:
            conn.rollback()
        return {"status": "error", "error": str(e)}
    finally:
        if conn:
            conn.close()
