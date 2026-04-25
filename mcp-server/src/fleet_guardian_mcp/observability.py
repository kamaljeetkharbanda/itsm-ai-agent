"""
Observability: structured JSON logging + X-Ray instrumentation.

CloudWatch parses JSON log lines automatically into searchable fields.
X-Ray traces distributed calls across Lambda -> REST API -> DynamoDB
when X-Ray daemon is configured (it is, in our Lambda config).
"""
from __future__ import annotations

import logging
import sys
from typing import Any

import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars

from fleet_guardian_mcp.config import get_settings


def configure_logging() -> None:
    """Configure structlog to emit JSON to stdout. Called once at startup."""
    settings = get_settings()

    # Standard library logging at the chosen level
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
    )

    # structlog processor pipeline: contextvars -> level -> timestamp -> JSON
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, settings.log_level.upper(), logging.INFO),
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Return a logger; bind to a name if provided."""
    return structlog.get_logger(name) if name else structlog.get_logger()


def bind_request_context(
    *,
    request_id: str | None = None,
    tool_name: str | None = None,
    **extra: Any,
) -> None:
    """Bind contextual fields that all subsequent log lines will include."""
    ctx: dict[str, Any] = {}
    if request_id:
        ctx["request_id"] = request_id
    if tool_name:
        ctx["tool_name"] = tool_name
    ctx.update(extra)
    if ctx:
        bind_contextvars(**ctx)


def clear_request_context() -> None:
    """Clear request-scoped contextvars - called between Lambda invocations."""
    clear_contextvars()


def configure_xray() -> None:
    """
    Instrument boto3 and httpx with X-Ray when running in Lambda.

    The X-Ray SDK auto-instruments boto3. For httpx we add manual subsegments
    inside the REST client so we get a coherent trace tree:
        invocation -> tool call -> REST call -> DynamoDB call
    """
    settings = get_settings()
    if not settings.enable_xray:
        return

    try:
        from aws_xray_sdk.core import patch_all, xray_recorder

        # Patch boto3 (used by REST client backing) and requests/httpx libs
        patch_all()
        xray_recorder.configure(service=settings.server_name)
    except ImportError:
        # X-Ray SDK not installed (e.g. local dev) - skip silently
        get_logger(__name__).debug("xray_sdk_not_available")
    except Exception as exc:
        # Never let observability setup break the server
        get_logger(__name__).warning("xray_setup_failed", error=str(exc))
