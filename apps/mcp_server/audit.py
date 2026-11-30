"""
Structured audit logging for every MCP tool invocation.
Logs to stdout (captured by CloudWatch when running on ECS/Lambda).
"""

import json
import logging
import sys
from datetime import datetime, timezone

_logger = logging.getLogger("mcp_audit")
_logger.setLevel(logging.INFO)
_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(logging.Formatter("%(message)s"))
_logger.addHandler(_handler)


def log_call(tool: str, params: dict, session_id: str = "unknown") -> None:
    _logger.info(json.dumps({
        "event": "mcp_tool_called",
        "tool": tool,
        "params": params,
        "session_id": session_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }))


def log_result(tool: str, success: bool, session_id: str = "unknown", error: str = "") -> None:
    _logger.info(json.dumps({
        "event": "mcp_tool_result",
        "tool": tool,
        "success": success,
        "error": error,
        "session_id": session_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }))
