"""
MCP server: registers all tools, builds the Starlette ASGI app for
Streamable HTTP transport.

Architecture:
  - Starlette app = the ASGI HTTP server
  - StreamableHTTPSessionManager = MCP protocol layer over HTTP
  - mcp.server.lowlevel.Server = MCP tool registry + dispatch
  - tools/ modules = business logic, one per tool

Lambda Web Adapter wraps this ASGI app so the same code runs on Lambda
(via the adapter) and locally (via uvicorn) without modification.
"""
from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.types import TextContent, Tool
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.types import Receive, Scope, Send

from fleet_guardian_mcp.config import Settings, get_settings
from fleet_guardian_mcp.observability import (
    bind_request_context,
    clear_request_context,
    configure_logging,
    configure_xray,
    get_logger,
)
from fleet_guardian_mcp.services.rest_client import (
    FleetGuardianAPIError,
    FleetGuardianRESTClient,
)
from fleet_guardian_mcp.tools import all_tools
from fleet_guardian_mcp.tools.base import BaseTool

logger = get_logger(__name__)


def build_mcp_server(settings: Settings) -> Server:
    """Build and configure the MCP Server with all 7 Fleet Guardian tools."""
    server: Server = Server(name=settings.server_name, version=settings.server_version)
    tools: list[BaseTool] = all_tools()
    tool_index: dict[str, BaseTool] = {t.name: t for t in tools}

    @server.list_tools()
    async def _list_tools() -> list[Tool]:
        return [
            Tool(
                name=t.name,
                description=t.description,
                inputSchema=t.input_schema,
            )
            for t in tools
        ]

    @server.call_tool()
    async def _call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
        request_id = str(uuid.uuid4())
        bind_request_context(request_id=request_id, tool_name=name)
        log = get_logger(__name__)
        log.info("tool_call_received", arguments=arguments)

        if name not in tool_index:
            log.warning("tool_not_found")
            error_payload = {"error": "tool_not_found", "message": f"Unknown tool: {name}"}
            clear_request_context()
            return [TextContent(type="text", text=json.dumps(error_payload))]

        tool = tool_index[name]
        rest_client = FleetGuardianRESTClient(
            base_url=settings.api_url,
            api_key=settings.api_key.get_secret_value(),
            timeout=settings.request_timeout_seconds,
            max_connections=settings.request_max_connections,
        )

        try:
            async with rest_client:
                result = await tool.execute(arguments, rest_client)
            log.info("tool_call_success")
            return [TextContent(type="text", text=json.dumps(result, default=str, indent=2))]

        except FleetGuardianAPIError as exc:
            log.warning("upstream_error", error=str(exc), status_code=exc.status_code)
            payload = {
                "error": "upstream_api_error",
                "message": str(exc),
                "status_code": exc.status_code,
                "path": exc.path,
            }
            return [TextContent(type="text", text=json.dumps(payload))]

        except ValueError as exc:
            log.info("invalid_arguments", error=str(exc))
            payload = {"error": "invalid_arguments", "message": str(exc)}
            return [TextContent(type="text", text=json.dumps(payload))]

        except Exception as exc:
            # Last-resort catch - log full trace, return generic error
            log.exception("tool_execution_failed", error=str(exc))
            payload = {
                "error": "internal_error",
                "message": "Tool execution failed - see server logs",
                "request_id": request_id,
            }
            return [TextContent(type="text", text=json.dumps(payload))]

        finally:
            clear_request_context()

    return server


def build_app() -> Starlette:
    """
    Build the Starlette ASGI application.

    Routes:
      GET  /health            -> simple readiness probe
      *    /mcp[/...]         -> MCP Streamable HTTP transport
    """
    configure_logging()
    configure_xray()

    settings = get_settings()
    mcp_server = build_mcp_server(settings)

    # Streamable HTTP session manager (stateless mode for Lambda)
    session_manager = StreamableHTTPSessionManager(
        app=mcp_server,
        event_store=None,
        json_response=False,
        stateless=True,
    )

    async def health(_request: Request) -> JSONResponse:
        """Liveness/readiness probe used by Lambda Web Adapter."""
        return JSONResponse({
            "service": settings.server_name,
            "version": settings.server_version,
            "environment": settings.environment,
            "status": "healthy",
        })

    async def mcp_handler(scope: Scope, receive: Receive, send: Send) -> None:
        """ASGI handler for the MCP Streamable HTTP endpoint."""
        await session_manager.handle_request(scope, receive, send)

    @asynccontextmanager
    async def lifespan(_app: Starlette) -> AsyncIterator[None]:
        """Run the session manager's task group for the app lifetime."""
        async with session_manager.run():
            logger.info(
                "server_started",
                server=settings.server_name,
                version=settings.server_version,
                environment=settings.environment,
            )
            yield
            logger.info("server_shutting_down")

    app = Starlette(
        debug=False,
        routes=[
            Route("/health", endpoint=health, methods=["GET"]),
            Mount("/mcp", app=mcp_handler),
        ],
        lifespan=lifespan,
    )
    return app
