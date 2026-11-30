"""
IAM role assumption via STS.
Read tools assume READ_ROLE_ARN — write tools assume WRITE_ROLE_ARN.
Tokens are short-lived (15 min) and never stored beyond the request.
"""

import boto3
from apps.mcp_server.config import (
    READ_ROLE_ARN,
    WRITE_ROLE_ARN,
    AWS_REGION,
    STS_DURATION_SECONDS,
)


def _assume_role(role_arn: str, session_name: str) -> boto3.Session:
    if not role_arn:
        # No role configured — use ambient credentials (local dev only)
        return boto3.Session(region_name=AWS_REGION)
    sts = boto3.client("sts", region_name=AWS_REGION)
    creds = sts.assume_role(
        RoleArn=role_arn,
        RoleSessionName=session_name,
        DurationSeconds=STS_DURATION_SECONDS,
    )["Credentials"]
    return boto3.Session(
        aws_access_key_id=creds["AccessKeyId"],
        aws_secret_access_key=creds["SecretAccessKey"],
        aws_session_token=creds["SessionToken"],
        region_name=AWS_REGION,
    )


def get_read_client(service: str) -> boto3.client:
    session = _assume_role(READ_ROLE_ARN, "mcp-read-session")
    return session.client(service)


def get_write_client(service: str) -> boto3.client:
    session = _assume_role(WRITE_ROLE_ARN, "mcp-write-session")
    return session.client(service)
