"""
Networking MCP tools — read-only AWS VPC operations.
All calls use the read-only IAM role via auth.get_read_client().
Raw AWS responses are sanitized before being returned to the agent.
"""

from apps.mcp_server.auth import get_read_client
from apps.mcp_server.sanitizer import (
    sanitize_vpc,
    sanitize_subnets,
    sanitize_security_groups,
    sanitize_route_tables,
)


def query_network_topology(vpc_id: str) -> dict:
    """
    Return VPC topology: subnets, security groups, and route tables.
    Uses read-only IAM role. Raw AWS responses are sanitized — no account
    IDs, ARNs, or owner info returned to the agent.
    """
    ec2 = get_read_client("ec2")

    vpc_raw = ec2.describe_vpcs(VpcIds=[vpc_id])
    subnets_raw = ec2.describe_subnets(Filters=[{"Name": "vpc-id", "Values": [vpc_id]}])
    sgs_raw = ec2.describe_security_groups(Filters=[{"Name": "vpc-id", "Values": [vpc_id]}])
    rts_raw = ec2.describe_route_tables(Filters=[{"Name": "vpc-id", "Values": [vpc_id]}])

    return {
        **sanitize_vpc(vpc_raw),
        **sanitize_subnets(subnets_raw),
        **sanitize_security_groups(sgs_raw),
        **sanitize_route_tables(rts_raw),
    }


def trace_packet_path(source_id: str, destination_id: str) -> dict:
    """
    Start a Network Insights analysis between two endpoints and return
    the reachability result. Uses read-only IAM role.
    """
    ec2 = get_read_client("ec2")

    path = ec2.create_network_insights_path(
        Source=source_id,
        Destination=destination_id,
        Protocol="tcp",
    )
    path_id = path["NetworkInsightsPath"]["NetworkInsightsPathId"]

    analysis = ec2.start_network_insights_analysis(
        NetworkInsightsPathId=path_id,
    )
    analysis_id = analysis["NetworkInsightsAnalysis"]["NetworkInsightsAnalysisId"]

    # Return IDs for the caller to poll — analysis is async
    return {
        "path_id": path_id,
        "analysis_id": analysis_id,
        "status": "started",
        "note": "Poll describe_network_insights_analyses with analysis_id for results.",
    }
