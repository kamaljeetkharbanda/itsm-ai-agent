"""
Configuration loaded from environment variables with type validation.

Production note: in real deployment, sensitive values (API keys) should
come from AWS Secrets Manager or Parameter Store, not env vars.
For Phase 1A.5 we read env vars set by the Lambda function configuration.
"""
from functools import lru_cache

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. All values come from environment."""

    model_config = SettingsConfigDict(
        env_prefix="FLEET_GUARDIAN_",
        case_sensitive=False,
        extra="ignore",
    )

    # Phase 1A REST API (the data source we wrap)
    api_url: HttpUrl = Field(
        ...,
        description="Phase 1A AWS API Gateway invoke URL (e.g. https://abc.execute-api.us-east-1.amazonaws.com/prod)",
    )
    api_key: SecretStr = Field(
        ...,
        description="Phase 1A API key value for x-api-key header",
    )

    # MCP server identity
    server_name: str = Field(
        default="fleet-guardian-aws",
        description="MCP server name advertised to clients",
    )
    server_version: str = Field(
        default="1.0.0",
        description="MCP server version advertised to clients",
    )

    # HTTP transport tuning
    request_timeout_seconds: float = Field(
        default=10.0, ge=1.0, le=60.0,
        description="Timeout for upstream REST calls",
    )
    request_max_connections: int = Field(
        default=20, ge=1, le=100,
        description="HTTP client connection pool size",
    )

    # Observability
    log_level: str = Field(
        default="INFO",
        description="Python logging level (DEBUG, INFO, WARNING, ERROR)",
    )
    enable_xray: bool = Field(
        default=True,
        description="Enable AWS X-Ray instrumentation when in Lambda",
    )

    # Operational
    environment: str = Field(
        default="dev",
        description="Deployment environment label (dev, staging, prod)",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings - read once per Lambda container lifetime."""
    return Settings()  # type: ignore[call-arg]
