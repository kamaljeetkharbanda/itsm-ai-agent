"""
Configuration loaded from environment variables.

Two distinct namespaces of env vars matter:

1. SERVICENOW_* - consumed by the upstream mcp-server-servicenow package.
   These are read directly by that package's CLI/config layer:
     SERVICENOW_INSTANCE_URL
     SERVICENOW_AUTH_TYPE  (basic | oauth | api_key)
     SERVICENOW_USERNAME
     SERVICENOW_PASSWORD

2. FLEET_GUARDIAN_* - our wrapper-level settings.
   We use these for observability, server name, etc.

Production note: in real deployment, SERVICENOW_PASSWORD should come from
AWS Secrets Manager, not Lambda env vars. For Phase 1B we wire it directly
in env vars (Lambda console hides them). Phase 1C will swap to OAuth.
"""
from __future__ import annotations

from enum import Enum
from functools import lru_cache

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthType(str, Enum):
    BASIC = "basic"
    OAUTH = "oauth"
    API_KEY = "api_key"


class WrapperSettings(BaseSettings):
    """Wrapper-level settings (observability, server identity)."""

    model_config = SettingsConfigDict(
        env_prefix="FLEET_GUARDIAN_",
        case_sensitive=False,
        extra="ignore",
    )

    server_name: str = Field(default="fleet-guardian-servicenow")
    server_version: str = Field(default="1.0.0")
    log_level: str = Field(default="INFO")
    enable_xray: bool = Field(default=True)
    environment: str = Field(default="dev")


class ServiceNowSettings(BaseSettings):
    """ServiceNow connection settings consumed by the upstream package."""

    model_config = SettingsConfigDict(
        env_prefix="SERVICENOW_",
        case_sensitive=False,
        extra="ignore",
    )

    instance_url: HttpUrl = Field(..., description="https://<instance>.service-now.com")
    auth_type: AuthType = Field(default=AuthType.BASIC)
    username: str = Field(...)
    password: SecretStr = Field(...)
    timeout: int = Field(default=30, ge=5, le=120)
    debug: bool = Field(default=False)


@lru_cache(maxsize=1)
def get_wrapper_settings() -> WrapperSettings:
    return WrapperSettings()  # type: ignore[call-arg]


@lru_cache(maxsize=1)
def get_servicenow_settings() -> ServiceNowSettings:
    return ServiceNowSettings()  # type: ignore[call-arg]
