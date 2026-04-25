"""
Local development entry point.

Run with:
    pip install -e .
    fleet-guardian-mcp           # console script (preferred)
    python -m fleet_guardian_mcp # module form

Reads FLEET_GUARDIAN_API_URL and FLEET_GUARDIAN_API_KEY from environment.
"""
import argparse
import sys

import uvicorn

from fleet_guardian_mcp.server import build_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Fleet Guardian MCP Server (local dev)")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default 8000)")
    parser.add_argument("--reload", action="store_true", help="Auto-reload on code change")
    args = parser.parse_args()

    if args.reload:
        # uvicorn needs an import string to reload
        uvicorn.run(
            "fleet_guardian_mcp.lambda_handler:app",
            host=args.host,
            port=args.port,
            reload=True,
            log_level="info",
        )
    else:
        app = build_app()
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    sys.exit(main())
