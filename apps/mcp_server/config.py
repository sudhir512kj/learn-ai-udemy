"""
MCP server configuration.
All role ARNs and security policy come from environment variables — never hardcoded.
"""

import os

# IAM role ARNs — set in .env or environment
READ_ROLE_ARN = os.getenv("MCP_READ_ROLE_ARN", "")
WRITE_ROLE_ARN = os.getenv("MCP_WRITE_ROLE_ARN", "")

AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")

# STS session duration for assumed roles (seconds) — 15 minutes max
STS_DURATION_SECONDS = 900

# Actions that are permanently blocked regardless of IAM policy or agent decision
DENY_LIST = {
    "ec2:DeleteVpc",
    "ec2:DeleteSubnet",
    "ec2:DeleteRouteTable",
    "ec2:DeleteInternetGateway",
    "ec2:DeleteSecurityGroup",
    "iam:DeleteRole",
    "iam:AttachRolePolicy",
    "iam:DetachRolePolicy",
    "iam:CreateUser",
    "iam:DeleteUser",
    "rds:DeleteDBInstance",
    "s3:DeleteBucket",
}

# Allowed AWS regions — agent cannot query resources outside these
ALLOWED_REGIONS = {
    os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
}
