"""
Unit tests for config loading and validation.

These verify that:
  - Settings load correctly from env vars
  - Required vars cause validation errors when missing
  - Sensitive values are wrapped in SecretStr
  - The two namespaces (FLEET_GUARDIAN_*, SERVICENOW_*) don't bleed into each other
"""
from __future__ import annotations

import pytest
from pydantic import SecretStr, ValidationError

from fleet_guardian_servicenow_mcp.config import (
    AuthType,
    ServiceNowSettings,
    WrapperSettings,
    get_servicenow_settings,
    get_wrapper_settings,
)


class TestWrapperSettings:
    def test_loads_defaults_with_no_overrides(self) -> None:
        s = get_wrapper_settings()
        assert s.server_name == "fleet-guardian-servicenow"
        assert s.server_version == "1.0.0"
        assert s.environment == "dev"

    def test_log_level_can_be_overridden(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("FLEET_GUARDIAN_LOG_LEVEL", "DEBUG")
        get_wrapper_settings.cache_clear()
        s = get_wrapper_settings()
        assert s.log_level == "DEBUG"

    def test_enable_xray_parses_bool_strings(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("FLEET_GUARDIAN_ENABLE_XRAY", "true")
        get_wrapper_settings.cache_clear()
        assert get_wrapper_settings().enable_xray is True


class TestServiceNowSettings:
    def test_loads_from_env_vars(self) -> None:
        s = get_servicenow_settings()
        assert str(s.instance_url) == "https://test.service-now.com/"
        assert s.auth_type == AuthType.BASIC
        assert s.username == "test-user"
        # Password should be SecretStr-wrapped
        assert isinstance(s.password, SecretStr)
        assert s.password.get_secret_value() == "test-password-do-not-use"

    def test_password_not_in_repr(self) -> None:
        """Password value should never appear in repr - critical for log safety."""
        s = get_servicenow_settings()
        assert "test-password-do-not-use" not in repr(s)
        assert "test-password-do-not-use" not in str(s)

    def test_missing_instance_url_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("SERVICENOW_INSTANCE_URL", raising=False)
        get_servicenow_settings.cache_clear()
        with pytest.raises(ValidationError) as exc_info:
            ServiceNowSettings()  # type: ignore[call-arg]
        assert "instance_url" in str(exc_info.value).lower()

    def test_missing_username_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("SERVICENOW_USERNAME", raising=False)
        get_servicenow_settings.cache_clear()
        with pytest.raises(ValidationError) as exc_info:
            ServiceNowSettings()  # type: ignore[call-arg]
        assert "username" in str(exc_info.value).lower()

    def test_invalid_url_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("SERVICENOW_INSTANCE_URL", "not-a-url")
        get_servicenow_settings.cache_clear()
        with pytest.raises(ValidationError):
            ServiceNowSettings()  # type: ignore[call-arg]

    def test_timeout_bounds_enforced(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("SERVICENOW_TIMEOUT", "200")
        get_servicenow_settings.cache_clear()
        with pytest.raises(ValidationError):
            ServiceNowSettings()  # type: ignore[call-arg]

    @pytest.mark.parametrize("auth_type", ["basic", "oauth", "api_key"])
    def test_all_auth_types_accepted(self, monkeypatch: pytest.MonkeyPatch, auth_type: str) -> None:
        monkeypatch.setenv("SERVICENOW_AUTH_TYPE", auth_type)
        get_servicenow_settings.cache_clear()
        s = get_servicenow_settings()
        assert s.auth_type.value == auth_type

    def test_invalid_auth_type_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("SERVICENOW_AUTH_TYPE", "saml")  # Not supported
        get_servicenow_settings.cache_clear()
        with pytest.raises(ValidationError):
            ServiceNowSettings()  # type: ignore[call-arg]


class TestNamespaceIsolation:
    """The two settings classes must not read each other's env vars."""

    def test_wrapper_does_not_read_servicenow_vars(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # Wrapper has no `username` or `password` field, so this should be ignored
        monkeypatch.setenv("SERVICENOW_USERNAME", "should-be-ignored-by-wrapper")
        get_wrapper_settings.cache_clear()
        w = get_wrapper_settings()
        assert not hasattr(w, "username")

    def test_servicenow_does_not_read_wrapper_vars(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("FLEET_GUARDIAN_SERVER_NAME", "wrong")
        get_servicenow_settings.cache_clear()
        s = get_servicenow_settings()
        assert not hasattr(s, "server_name")
