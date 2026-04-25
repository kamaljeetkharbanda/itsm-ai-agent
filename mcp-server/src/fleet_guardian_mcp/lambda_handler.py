"""
Lambda Web Adapter ASGI entry point.

The Dockerfile's ENTRYPOINT runs:
    python -m uvicorn fleet_guardian_mcp.lambda_handler:app --host 0.0.0.0 --port 8080

So `app` must be discoverable at module level. uvicorn imports this module,
finds `app`, and serves it. Lambda Web Adapter sits in front and forwards
each Lambda invocation as an HTTP request.

There is no `handler(event, context)` function here - that signature belongs
to native Lambda Python deployments, NOT Lambda Web Adapter deployments.
"""
from fleet_guardian_mcp.server import build_app

# uvicorn import target - must be module-level for Dockerfile ENTRYPOINT to work.
app = build_app()
