"""
MCP server entry point.
Run with: python -m apps.mcp_server.server

Every tool call passes through:
  1. Input validation (validator.py)
  2. Deny-list check (config.py)
  3. IAM role assumption (auth.py)
  4. AWS / DB call (tools/)
  5. Output sanitization (sanitizer.py)
  6. Audit logging (audit.py)
"""

import json

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from apps.mcp_server import validator, audit
from apps.mcp_server.config import DENY_LIST
from apps.mcp_server.tools.networking import query_network_topology, trace_packet_path
from apps.mcp_server.tools.database import query_database_schema, execute_database_change
from apps.dbms_assistant.config import PG_CONFIG

app = Server("learn-ai-mcp-server")


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="query_network_topology",
            description=(
                "Return VPC topology (subnets, security groups, route tables) for a given VPC ID. "
                "Read-only. Sensitive fields are stripped before returning."
            ),
            inputSchema={
                "type": "object",
                "properties": {"vpc_id": {"type": "string", "description": "VPC ID e.g. vpc-0abc1234"}},
                "required": ["vpc_id"],
            },
        ),
        Tool(
            name="trace_packet_path",
            description=(
                "Start a Network Insights analysis between two security group endpoints. "
                "Returns path_id and analysis_id to poll for reachability results."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "source_id": {"type": "string", "description": "Source security group ID"},
                    "destination_id": {"type": "string", "description": "Destination security group ID"},
                },
                "required": ["source_id", "destination_id"],
            },
        ),
        Tool(
            name="query_database_schema",
            description=(
                "Return PostgreSQL schema information. "
                "If table_name is provided, returns columns and types. "
                "Otherwise returns all public table names."
            ),
            inputSchema={
                "type": "object",
                "properties": {"table_name": {"type": "string", "description": "Optional table name"}},
            },
        ),
        Tool(
            name="execute_database_change",
            description=(
                "Execute a pre-approved mutating SQL statement. "
                "Human approval must be obtained before calling this tool. "
                "Permanently blocked actions will raise an error regardless of input."
            ),
            inputSchema={
                "type": "object",
                "properties": {"sql": {"type": "string", "description": "Mutating SQL to execute"}},
                "required": ["sql"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    session_id = arguments.pop("_session_id", "unknown")
    audit.log_call(tool=name, params=arguments, session_id=session_id)

    try:
        result = await _dispatch(name, arguments)
        audit.log_result(tool=name, success=True, session_id=session_id)
        return [TextContent(type="text", text=json.dumps(result))]

    except (ValueError, PermissionError) as e:
        audit.log_result(tool=name, success=False, session_id=session_id, error=str(e))
        return [TextContent(type="text", text=json.dumps({"error": str(e)}))]

    except Exception as e:
        audit.log_result(tool=name, success=False, session_id=session_id, error=str(e))
        return [TextContent(type="text", text=json.dumps({"error": "Internal server error"}))]


async def _dispatch(name: str, arguments: dict) -> dict:
    if name == "query_network_topology":
        params = validator.validate_query_network_topology(arguments)
        return query_network_topology(**params)

    if name == "trace_packet_path":
        params = validator.validate_trace_packet_path(arguments)
        return trace_packet_path(**params)

    if name == "query_database_schema":
        params = validator.validate_query_database_schema(arguments)
        return query_database_schema(pg_config=PG_CONFIG, **params)

    if name == "execute_database_change":
        params = validator.validate_execute_database_change(arguments)
        # Deny-list check at server level — independent of IAM
        verb = params["sql"].strip().split()[0].upper()
        if f"ec2:{verb}" in DENY_LIST or f"rds:{verb}" in DENY_LIST:
            raise PermissionError(f"Action '{verb}' is permanently blocked by server policy.")
        return execute_database_change(pg_config=PG_CONFIG, **params)

    raise ValueError(f"Unknown tool: {name}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(stdio_server(app))
