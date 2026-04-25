"""
Build the Starlette ASGI app that:
  1. Health-checks at GET /health (used by Lambda Web Adapter readiness probe)
  2. Mounts the community ServiceNow MCP server's Streamable HTTP app at /mcp

Architecture:
  - servicenow_mcp.server.mcp is a FastMCP instance with 19 ServiceNow tools
  - We bootstrap it by calling init_services(config) before the app starts
  - mcp.http_app(transport="streamable-http", stateless_http=True) returns
    a Starlette ASGI app that handles MCP protocol over HTTP
  - We mount that as a sub-app under /mcp in our outer Starlette app

Why stateless_http=True:
  Lambda is stateless across invocations. With stateful HTTP, MCP would
  expect to keep session state in memory between client requests, which
  doesn't survive Lambda cold starts. Stateless mode treats each HTTP
  request as a fresh MCP exchange - the right model for serverless.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from fleet_guardian_servicenow_mcp.config import (
    get_servicenow_settings,
    get_wrapper_settings,
)
from fleet_guardian_servicenow_mcp.observability import (
    configure_logging,
    configure_xray,
    get_logger,
)

logger = get_logger(__name__)


def _bootstrap_servicenow_mcp():
    """
    Initialize the community ServiceNow MCP server with our config.

    Returns the bootstrapped FastMCP instance.

    The community package separates configuration (init_services) from
    tool definitions (loaded eagerly when the package's tools/ submodules
    import). We pass config explicitly here rather than relying on the
    package's CLI-style env-var reading, because env vars are already
    being set by Lambda configuration but we want to validate them via
    our Pydantic Settings layer first.
    """
    # Lazy import - the community package emits log lines on import that
    # we want to happen AFTER our logging is configured.
    from servicenow_mcp.server import init_services, mcp
    from servicenow_mcp.utils.config import (
        AuthConfig,
        AuthType,
        BasicAuthConfig,
        ServerConfig,
    )

    sn = get_servicenow_settings()

    if sn.auth_type.value != "basic":
        # We're scoped to basic auth for Phase 1B (PDI compatibility).
        # OAuth path is reserved for Phase 1C with Okta.
        raise RuntimeError(
            f"Phase 1B supports basic auth only; got auth_type={sn.auth_type.value}"
        )

    config = ServerConfig(
        instance_url=str(sn.instance_url).rstrip("/"),
        auth=AuthConfig(
            type=AuthType.BASIC,
            basic=BasicAuthConfig(
                username=sn.username,
                password=sn.password.get_secret_value(),
            ),
        ),
        debug=sn.debug,
        timeout=sn.timeout,
    )
    init_services(config)
    logger.info(
        "servicenow_mcp_bootstrapped",
        instance_url=str(sn.instance_url),
        auth_type=sn.auth_type.value,
        timeout_seconds=sn.timeout,
    )
    return mcp


def build_app() -> Starlette:
    """
    Build and return the outer Starlette app.

    Routes:
      GET  /health  -> readiness probe used by Lambda Web Adapter
      *    /mcp/*   -> community FastMCP's Streamable HTTP transport
    """
    configure_logging()
    configure_xray()

    wrapper = get_wrapper_settings()
    sn_mcp = _bootstrap_servicenow_mcp()

    # Build the FastMCP HTTP sub-app.
    # NOTE: in FastMCP 3.x the path argument here is the path WITHIN the
    # sub-app where MCP responds. We mount the sub-app at /mcp in the outer
    # app, so we set path=/ here so MCP responds at /mcp (not /mcp/mcp).
    mcp_app = sn_mcp.http_app(
        path="/",
        transport="streamable-http",
        stateless_http=True,
    )

    async def health(_request: Request) -> JSONResponse:
        return JSONResponse({
            "service": wrapper.server_name,
            "version": wrapper.server_version,
            "environment": wrapper.environment,
            "status": "healthy",
            "upstream": "mcp-server-servicenow",
        })

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        # Run the FastMCP app's own lifespan inside ours so its session
        # manager starts/stops with our app.
        async with mcp_app.lifespan(mcp_app):
            logger.info(
                "server_started",
                server=wrapper.server_name,
                version=wrapper.server_version,
                environment=wrapper.environment,
            )
            yield
            logger.info("server_shutting_down")

    return Starlette(
        debug=False,
        routes=[
            Route("/health", endpoint=health, methods=["GET"]),
            Mount("/mcp", app=mcp_app),
        ],
        lifespan=lifespan,
    )
