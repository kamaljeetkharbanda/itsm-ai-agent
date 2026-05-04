"""
Build the Starlette ASGI app that:
  1. Health-checks at GET /health (used by Lambda Web Adapter readiness probe)
  2. Mounts the community ServiceNow MCP server's Streamable HTTP app at /mcp

CRITICAL ORDERING (mirrored from upstream cli.py main()):
  1. init_services(config) - sets up config and auth manager singletons
  2. Import each tool module by name - triggers @mcp.tool() decorators which
     register every tool function against the FastMCP singleton.
     The tools/__init__.py is empty, so importing the package does nothing -
     each module must be imported individually.
  3. mcp.http_app(...) - build HTTP transport, which now sees the tools

If step 2 imports are skipped or wrong, MCP server starts cleanly but
tools/list returns an empty array (the bug we hit in Phase 1B).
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


def _count_registered_tools(mcp) -> dict:
    """Diagnostic helper - tries multiple FastMCP attribute paths."""
    paths_to_try = [
        ("_tool_manager._tools", lambda m: len(m._tool_manager._tools)),
        ("_tools", lambda m: len(m._tools)),
        ("tools", lambda m: len(m.tools)),
        ("tool_manager.tools", lambda m: len(m.tool_manager.tools)),
        ("_tool_manager.tools", lambda m: len(m._tool_manager.tools)),
    ]
    for path, getter in paths_to_try:
        try:
            count = getter(mcp)
            return {"count": count, "via": path}
        except (AttributeError, TypeError):
            continue
    try:
        attrs = [a for a in dir(mcp) if "tool" in a.lower() and not a.startswith("__")]
        return {"count": "unknown", "via": "none", "candidate_attrs": attrs}
    except Exception:
        return {"count": "unknown", "via": "none", "candidate_attrs": []}


def _bootstrap_servicenow_mcp():
    """
    Initialize the community ServiceNow MCP server with our config.
    Mirror cli.py's main() bootstrap sequence exactly.
    """
    from servicenow_mcp.server import init_services, mcp
    from servicenow_mcp.utils.config import (
        AuthConfig,
        AuthType,
        BasicAuthConfig,
        ServerConfig,
    )

    sn = get_servicenow_settings()

    if sn.auth_type.value != "basic":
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

    # Import tool and resource modules to trigger @mcp.tool() decorators.
    # Each module registers a set of tools by decorating module-level functions.
    # tools/__init__.py is empty, so each module must be imported by name.
    # This sequence mirrors the upstream cli.py exactly.
    import servicenow_mcp.tools.table_tools       # noqa: F401
    import servicenow_mcp.tools.cmdb_tools        # noqa: F401
    import servicenow_mcp.tools.system_tools      # noqa: F401
    import servicenow_mcp.tools.update_set_tools  # noqa: F401
    import servicenow_mcp.resources               # noqa: F401

    tool_info = _count_registered_tools(mcp)

    logger.info(
        "servicenow_mcp_bootstrapped",
        instance_url=str(sn.instance_url),
        auth_type=sn.auth_type.value,
        timeout_seconds=sn.timeout,
        tool_count=tool_info.get("count"),
        tool_count_via=tool_info.get("via"),
    )
    return mcp


def build_app() -> Starlette:
    """Build and return the outer Starlette app."""
    configure_logging()
    configure_xray()

    wrapper = get_wrapper_settings()
    sn_mcp = _bootstrap_servicenow_mcp()

    # stateless_http=True: each HTTP request is a self-contained MCP exchange.
    # No session management between requests. Required for our Apex client.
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