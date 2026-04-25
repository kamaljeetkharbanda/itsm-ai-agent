"""
ASGI entry point for Lambda Web Adapter / uvicorn.

The Dockerfile's ENTRYPOINT runs:
    python -m uvicorn fleet_guardian_servicenow_mcp.lambda_handler:app

So `app` must be discoverable at module level here. uvicorn imports this
module, finds `app`, and serves it. Lambda Web Adapter sits in front and
forwards each Lambda invocation as an HTTP request.
"""
from fleet_guardian_servicenow_mcp.server import build_app

# uvicorn import target - module-level binding required.
app = build_app()
