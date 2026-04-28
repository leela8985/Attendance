"""
AWS Service Connectors
- DynamoDB
- SNS (email alerts)

Reads configuration directly from environment variables so boto3
clients work correctly regardless of Flask application context.
"""

import os
import boto3
import logging

logger = logging.getLogger(__name__)

# ─── Read region once at import time ────────────────────────────────────────
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

# ─── Table name map (env → DynamoDB table name) ─────────────────────────────
TABLE_NAMES = {
    "DYNAMO_USERS_TABLE":      os.environ.get("DYNAMO_USERS_TABLE",      "sas_users"),
    "DYNAMO_COURSES_TABLE":    os.environ.get("DYNAMO_COURSES_TABLE",    "sas_courses"),
    "DYNAMO_ATTENDANCE_TABLE": os.environ.get("DYNAMO_ATTENDANCE_TABLE", "sas_attendance"),
    "DYNAMO_ENROLLMENT_TABLE": os.environ.get("DYNAMO_ENROLLMENT_TABLE", "sas_enrollment"),
}

# ─── Singleton clients ───────────────────────────────────────────────────────
_dynamodb = None
_sns      = None


def get_dynamodb():
    global _dynamodb
    if _dynamodb is None:
        logger.info("Initialising DynamoDB resource in region %s", AWS_REGION)
        _dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
    return _dynamodb


def get_sns():
    global _sns
    if _sns is None:
        logger.info("Initialising SNS client in region %s", AWS_REGION)
        _sns = boto3.client("sns", region_name=AWS_REGION)
    return _sns


# ─── Table helper ────────────────────────────────────────────────────────────

def table(name_key: str):
    """
    Returns a DynamoDB Table resource.
    name_key: one of the keys in TABLE_NAMES, e.g. 'DYNAMO_USERS_TABLE'
    """
    table_name = TABLE_NAMES.get(name_key)
    if not table_name:
        raise KeyError(f"Unknown table key: {name_key!r}. "
                       f"Valid keys: {list(TABLE_NAMES)}")
    return get_dynamodb().Table(table_name)


# ─── Health check ────────────────────────────────────────────────────────────

def check_dynamodb_connection() -> dict:
    """
    Tests DynamoDB connectivity.
    Returns {"ok": True/False, "tables": [...], "error": "..."}
    """
    try:
        client = boto3.client("dynamodb", region_name=AWS_REGION)
        resp   = client.list_tables()
        found  = [t for t in resp.get("TableNames", [])
                  if t in TABLE_NAMES.values()]
        missing = [v for v in TABLE_NAMES.values()
                   if v not in resp.get("TableNames", [])]
        return {
            "ok":      True,
            "region":  AWS_REGION,
            "tables":  found,
            "missing": missing,
        }
    except Exception as exc:
        logger.error("DynamoDB connection check failed: %s", exc)
        return {"ok": False, "error": str(exc)}
