"""
Tests verifying that the wrapper constructs correct auth config for the
upstream community package. We don't test the upstream package itself -
those are tested upstream. We just verify the wiring at our boundary.
"""
from __future__ import annotations

import pytest

from fleet_guardian_servicenow_mcp.config import AuthType, get_servicenow_settings


class TestServiceNowAuthWiring:
    """Ensure our config maps cleanly to what the upstream package expects."""

    def test_basic_auth_config_construction(self) -> None:
        from servicenow_mcp.utils.config import (
            AuthConfig,
            AuthType as UpstreamAuthType,
            BasicAuthConfig,
            ServerConfig,
        )

        sn = get_servicenow_settings()

        # This is the construction our server.py does at bootstrap time
        upstream_config = ServerConfig(
            instance_url=str(sn.instance_url).rstrip("/"),
            auth=AuthConfig(
                type=UpstreamAuthType.BASIC,
                basic=BasicAuthConfig(
                    username=sn.username,
                    password=sn.password.get_secret_value(),
                ),
            ),
            debug=sn.debug,
            timeout=sn.timeout,
        )

        assert upstream_config.instance_url == "https://test.service-now.com"
        assert upstream_config.auth.type == UpstreamAuthType.BASIC
        assert upstream_config.auth.basic is not None
        assert upstream_config.auth.basic.username == "test-user"
        assert upstream_config.timeout == 30

    def test_password_secret_value_extracted_correctly(self) -> None:
        sn = get_servicenow_settings()
        # The plain string must equal the original env var
        assert sn.password.get_secret_value() == "test-password-do-not-use"


class TestPhase1BAuthScopeRestriction:
    """
    Phase 1B is locked to basic auth only. OAuth path arrives in Phase 1C.
    We assert the wrapper rejects non-basic auth at bootstrap time so a
    misconfiguration fails fast rather than producing confusing errors later.
    """

    def test_oauth_currently_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("SERVICENOW_AUTH_TYPE", "oauth")
        get_servicenow_settings.cache_clear()

        # Importing server doesn't fail at import time, but bootstrap does.
        from fleet_guardian_servicenow_mcp.server import _bootstrap_servicenow_mcp

        with pytest.raises(RuntimeError) as exc_info:
            _bootstrap_servicenow_mcp()
        assert "basic auth only" in str(exc_info.value).lower()

    def test_api_key_currently_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("SERVICENOW_AUTH_TYPE", "api_key")
        get_servicenow_settings.cache_clear()

        from fleet_guardian_servicenow_mcp.server import _bootstrap_servicenow_mcp

        with pytest.raises(RuntimeError):
            _bootstrap_servicenow_mcp()
