"""Pytest fixtures shared across unit tests."""
from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _set_required_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Provide minimum env vars so Settings load without errors."""
    monkeypatch.setenv("SERVICENOW_INSTANCE_URL", "https://test.service-now.com")
    monkeypatch.setenv("SERVICENOW_AUTH_TYPE", "basic")
    monkeypatch.setenv("SERVICENOW_USERNAME", "test-user")
    monkeypatch.setenv("SERVICENOW_PASSWORD", "test-password-do-not-use")
    monkeypatch.setenv("FLEET_GUARDIAN_LOG_LEVEL", "WARNING")
    monkeypatch.setenv("FLEET_GUARDIAN_ENABLE_XRAY", "false")

    # Clear lru_cache between tests so monkeypatch takes effect
    from fleet_guardian_servicenow_mcp.config import (
        get_servicenow_settings,
        get_wrapper_settings,
    )
    get_wrapper_settings.cache_clear()
    get_servicenow_settings.cache_clear()
