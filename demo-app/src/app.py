import json
import os
from datetime import datetime, timezone

# for fun


def lambda_handler(event, context):
    """Handle GET /hello and GET /health."""

    path = event.get("path", "/hello")
    stage = os.environ.get("STAGE", "unknown")
    log_level = os.environ.get("LOG_LEVEL", "INFO")

    if path == "/health":
        return _response(200, {
            "status": "healthy",
            "stage": stage,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    # Default: /hello
    return _response(200, {
        "message": f"Hello from {stage.upper()} environment! 🚀",
        "stage": stage,
        "logLevel": log_level,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": {
            "path": event.get("path"),
            "method": event.get("httpMethod"),
            "queryParams": event.get("queryStringParameters"),
        },
    })


def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "X-Stage": os.environ.get("STAGE", "unknown"),
        },
        "body": json.dumps(body, default=str),
    }
