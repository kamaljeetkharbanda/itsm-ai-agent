"""
Fleet Guardian Device Health API - Lambda handler.

Handles 5 endpoints via API Gateway proxy integration:
  GET /device/{serial}/health     -> single device lookup
  GET /devices/degraded           -> list devices above risk threshold
  GET /users/{email}/devices      -> devices assigned to a user
  GET /batches/{batch_id}/devices -> devices in a known-bad batch
  GET /offices/{office}/health    -> regional health report

Plus:
  GET /                           -> service info
  GET /health                     -> health check

Auth: API Gateway API key (validated upstream, Lambda trusts it).
"""
import json
import logging
import os
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key, Attr

# Initialize once per Lambda container (reused across invocations)
DEVICES_TABLE = os.environ["DEVICES_TABLE"]
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")

logger = logging.getLogger()
logger.setLevel(LOG_LEVEL)

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(DEVICES_TABLE)


class DecimalEncoder(json.JSONEncoder):
    """DynamoDB returns Decimal for numbers; convert to int/float for JSON."""

    def default(self, obj):
        if isinstance(obj, Decimal):
            if obj % 1 == 0:
                return int(obj)
            return float(obj)
        return super().default(obj)


def response(status_code: int, body) -> dict:
    """Build API Gateway proxy response."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "X-Content-Type-Options": "nosniff",
        },
        "body": json.dumps(body, cls=DecimalEncoder),
    }


def error_response(status_code: int, message: str, details: dict = None) -> dict:
    body = {"error": message}
    if details:
        body["details"] = details
    return response(status_code, body)


def get_device_health(serial: str) -> dict:
    """GET /device/{serial}/health"""
    result = table.get_item(Key={"serial_number": serial})
    device = result.get("Item")
    if not device:
        return error_response(404, f"Device not found: {serial}")
    return response(200, device)


def list_degraded_devices(threshold: int, limit: int = 100) -> dict:
    """
    GET /devices/degraded?threshold=N

    Paginates through scan results to find ALL devices meeting threshold.
    DynamoDB's Scan applies Limit BEFORE FilterExpression, so we must
    paginate to ensure we find all matches across the full table.

    For 1000-device dataset this is fine. At larger scale, consider a GSI
    on risk_score band for efficient queries.
    """
    devices = []
    scan_kwargs = {
        "FilterExpression": Attr("risk_score").gte(threshold),
    }

    while True:
        result = table.scan(**scan_kwargs)
        devices.extend(result.get("Items", []))

        # Stop if no more pages or we have enough results
        if "LastEvaluatedKey" not in result or len(devices) >= limit:
            break

        scan_kwargs["ExclusiveStartKey"] = result["LastEvaluatedKey"]

    devices.sort(key=lambda d: d.get("risk_score", 0), reverse=True)
    return response(
        200,
        {
            "threshold": threshold,
            "count": len(devices[:limit]),
            "devices": devices[:limit],
        },
    )

def list_user_devices(email: str) -> dict:
    """GET /users/{email}/devices - uses by-user GSI."""
    result = table.query(
        IndexName="by-user",
        KeyConditionExpression=Key("assigned_to").eq(email),
    )
    devices = result.get("Items", [])
    return response(
        200,
        {
            "user": email,
            "count": len(devices),
            "devices": devices,
        },
    )


def list_batch_devices(batch_id: str) -> dict:
    """GET /batches/{batch_id}/devices - uses by-batch GSI (sparse)."""
    result = table.query(
        IndexName="by-batch",
        KeyConditionExpression=Key("known_bad_batch_id").eq(batch_id),
    )
    devices = result.get("Items", [])
    return response(
        200,
        {
            "batch_id": batch_id,
            "count": len(devices),
            "devices": devices,
        },
    )


def office_health_report(office: str) -> dict:
    """GET /offices/{office}/health - uses by-office GSI with aggregation."""
    result = table.query(
        IndexName="by-office",
        KeyConditionExpression=Key("assigned_office").eq(office),
    )
    devices = result.get("Items", [])
    if not devices:
        return error_response(404, f"No devices found for office: {office}")

    risk_scores = [int(d.get("risk_score", 0)) for d in devices]
    avg_risk = sum(risk_scores) / len(risk_scores) if risk_scores else 0

    return response(
        200,
        {
            "office": office,
            "device_count": len(devices),
            "avg_risk_score": round(avg_risk, 1),
            "degraded_count": sum(1 for r in risk_scores if r >= 75),
            "critical_count": sum(1 for r in risk_scores if r >= 90),
            "stolen_count": sum(1 for d in devices if d.get("stolen", False)),
            "sample_devices": devices[:10],
        },
    )


def parse_path(path: str):
    """Extract route + params from API Gateway proxy path."""
    parts = [p for p in path.strip("/").split("/") if p]

    if len(parts) == 0:
        return "root", {}

    if len(parts) == 1 and parts[0] == "health":
        return "health_check", {}

    if len(parts) == 3 and parts[0] == "device" and parts[2] == "health":
        return "device_health", {"serial": parts[1]}

    if len(parts) == 2 and parts[0] == "devices" and parts[1] == "degraded":
        return "degraded", {}

    if len(parts) == 3 and parts[0] == "users" and parts[2] == "devices":
        return "user_devices", {"email": parts[1]}

    if len(parts) == 3 and parts[0] == "batches" and parts[2] == "devices":
        return "batch_devices", {"batch_id": parts[1]}

    if len(parts) == 3 and parts[0] == "offices" and parts[2] == "health":
        return "office_health", {"office": parts[1]}

    return "unknown", {}


def lambda_handler(event: dict, context: Any) -> dict:
    """Main entry point invoked by API Gateway proxy integration."""
    try:
        path = event.get("path", "/")
        method = event.get("httpMethod", "GET")
        query = event.get("queryStringParameters") or {}

        logger.info(
            json.dumps(
                {
                    "event": "request",
                    "method": method,
                    "path": path,
                    "request_id": context.aws_request_id if context else "local",
                }
            )
        )

        if method != "GET":
            return error_response(405, f"Method {method} not allowed")

        route, params = parse_path(path)

        if route == "root" or route == "health_check":
            return response(
                200,
                {
                    "service": "fleet-guardian",
                    "status": "healthy",
                    "version": "1.0.0",
                },
            )

        if route == "device_health":
            return get_device_health(params["serial"])

        if route == "degraded":
            threshold = int(query.get("threshold", 75))
            limit = int(query.get("limit", 100))
            return list_degraded_devices(threshold, limit)

        if route == "user_devices":
            return list_user_devices(params["email"])

        if route == "batch_devices":
            return list_batch_devices(params["batch_id"])

        if route == "office_health":
            return office_health_report(params["office"])

        return error_response(404, f"Route not found: {method} {path}")

    except Exception as e:
        logger.exception("Unhandled error")
        return error_response(500, "Internal server error", {"message": str(e)})
