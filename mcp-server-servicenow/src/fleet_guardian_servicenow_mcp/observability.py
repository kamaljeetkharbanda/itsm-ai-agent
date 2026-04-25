"""
Observability: structured JSON logging + X-Ray instrumentation.

Same pattern as Phase 1A.5. CloudWatch parses JSON log lines automatically
into searchable fields. X-Ray traces distributed calls when the daemon is
configured (Lambda config enables it).
"""
from __future__ import annotations

import logging
import sys
from typing import Any

import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars

from fleet_guardian_servicenow_mcp.config import get_wrapper_settings


def configure_logging() -> None:
    """Configure structlog to emit JSON to stdout. Called once at startup."""
    settings = get_wrapper_settings()

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
    )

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
    return structlog.get_logger(name) if name else structlog.get_logger()


def bind_request_context(**extra: Any) -> None:
    if extra:
        bind_contextvars(**extra)


def clear_request_context() -> None:
    clear_contextvars()


def configure_xray() -> None:
    """Instrument outbound HTTP libs with X-Ray when running in Lambda."""
    settings = get_wrapper_settings()
    if not settings.enable_xray:
        return
    try:
        from aws_xray_sdk.core import patch_all, xray_recorder
        patch_all()
        xray_recorder.configure(service=settings.server_name)
    except ImportError:
        get_logger(__name__).debug("xray_sdk_not_available")
    except Exception as exc:
        get_logger(__name__).warning("xray_setup_failed", error=str(exc))
