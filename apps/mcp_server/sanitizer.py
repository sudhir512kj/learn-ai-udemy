"""
Output sanitization — strips sensitive fields from AWS responses before
they are returned to the agent. The agent never sees account IDs, ARNs,
internal tags, or owner information.
"""

_STRIP_KEYS = {
    "OwnerId", "OwnerAlias", "RequesterId",
    "Tags",
    "Associations",
}

_STRIP_ARN_KEYS = {
    "VpcArn", "SubnetArn", "GroupArn",
    "NetworkAclAssociationId",
}


def _strip_dict(d: dict) -> dict:
    return {
        k: _strip_value(v)
        for k, v in d.items()
        if k not in _STRIP_KEYS and k not in _STRIP_ARN_KEYS
        and not (isinstance(v, str) and v.startswith("arn:aws:"))
    }


def _strip_value(v):
    if isinstance(v, dict):
        return _strip_dict(v)
    if isinstance(v, list):
        return [_strip_value(i) for i in v]
    return v


def sanitize_vpc(raw: dict) -> dict:
    """Return only fields the agent needs from a VPC describe response."""
    vpcs = raw.get("Vpcs", [])
    return {
        "vpcs": [
            {
                "vpc_id": v.get("VpcId"),
                "cidr": v.get("CidrBlock"),
                "state": v.get("State"),
                "is_default": v.get("IsDefault"),
            }
            for v in vpcs
        ]
    }


def sanitize_subnets(raw: dict) -> dict:
    subnets = raw.get("Subnets", [])
    return {
        "subnets": [
            {
                "subnet_id": s.get("SubnetId"),
                "vpc_id": s.get("VpcId"),
                "cidr": s.get("CidrBlock"),
                "availability_zone": s.get("AvailabilityZone"),
                "available_ip_count": s.get("AvailableIpAddressCount"),
                "state": s.get("State"),
            }
            for s in subnets
        ]
    }


def sanitize_security_groups(raw: dict) -> dict:
    groups = raw.get("SecurityGroups", [])
    return {
        "security_groups": [
            {
                "group_id": g.get("GroupId"),
                "group_name": g.get("GroupName"),
                "description": g.get("Description"),
                "vpc_id": g.get("VpcId"),
                "ingress_rules": g.get("IpPermissions", []),
                "egress_rules": g.get("IpPermissionsEgress", []),
            }
            for g in groups
        ]
    }


def sanitize_route_tables(raw: dict) -> dict:
    tables = raw.get("RouteTables", [])
    return {
        "route_tables": [
            {
                "route_table_id": t.get("RouteTableId"),
                "vpc_id": t.get("VpcId"),
                "routes": t.get("Routes", []),
            }
            for t in tables
        ]
    }
