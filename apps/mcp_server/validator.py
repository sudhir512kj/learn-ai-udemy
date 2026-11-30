"""
Input validation for all MCP tools.
Every tool call is validated here before any AWS API is touched.
Raises ValueError with a clear message on any invalid input.
"""

import re

# Strict patterns for AWS resource IDs
_VPC_ID = re.compile(r"^vpc-[0-9a-f]{8,17}$")
_SUBNET_ID = re.compile(r"^subnet-[0-9a-f]{8,17}$")
_SG_ID = re.compile(r"^sg-[0-9a-f]{8,17}$")
_CIDR = re.compile(r"^\d{1,3}(\.\d{1,3}){3}/\d{1,2}$")
_TABLE_NAME = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]{0,62}$")
_REGION = re.compile(r"^[a-z]{2}-[a-z]+-\d$")


def _require(value: str, pattern: re.Pattern, name: str) -> str:
    value = value.strip()
    if not pattern.match(value):
        raise ValueError(f"Invalid {name}: '{value}'")
    return value


def validate_query_network_topology(params: dict) -> dict:
    return {"vpc_id": _require(params.get("vpc_id", ""), _VPC_ID, "vpc_id")}


def validate_trace_packet_path(params: dict) -> dict:
    return {
        "source_id": _require(params.get("source_id", ""), _SG_ID, "source_id"),
        "destination_id": _require(params.get("destination_id", ""), _SG_ID, "destination_id"),
    }


def validate_execute_network_change(params: dict) -> dict:
    action = params.get("action", "").strip()
    if not action:
        raise ValueError("action is required")
    resource_id = params.get("resource_id", "").strip()
    if not resource_id:
        raise ValueError("resource_id is required")
    # resource_id must be a known AWS resource ID format
    known = [_VPC_ID, _SUBNET_ID, _SG_ID]
    if not any(p.match(resource_id) for p in known):
        raise ValueError(f"resource_id '{resource_id}' does not match any known AWS resource ID format")
    return {"action": action, "resource_id": resource_id, "payload": params.get("payload", {})}


def validate_query_database_schema(params: dict) -> dict:
    table = params.get("table_name", "").strip()
    if table and not _TABLE_NAME.match(table):
        raise ValueError(f"Invalid table_name: '{table}'")
    return {"table_name": table}


def validate_execute_database_change(params: dict) -> dict:
    sql = params.get("sql", "").strip()
    if not sql:
        raise ValueError("sql is required")
    if len(sql) > 4096:
        raise ValueError("sql exceeds maximum length of 4096 characters")
    return {"sql": sql}
