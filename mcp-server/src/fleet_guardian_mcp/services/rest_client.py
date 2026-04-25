"""
Typed httpx client for the Phase 1A REST API.

Encapsulates: base URL, auth header, connection pooling, retries, timeouts,
structured error reporting. Tools never construct httpx requests directly -
they call methods on this class.

Production note: in a real production system we'd add:
- Circuit breaker (e.g. tenacity-based) to fail fast when upstream is unhealthy
- Cache for hot reads (Redis/ElastiCache) since device data is read 100x more than written
- Retry-with-jitter on transient 5xx
For Phase 1A.5 we keep it focused on correctness over resilience.
"""
from __future__ import annotations

from typing import Any, Optional

import httpx
from pydantic import HttpUrl

from fleet_guardian_mcp.models.device import (
    BatchDevicesResponse,
    DegradedDevicesResponse,
    Device,
    OfficeHealthReport,
    UserDevicesResponse,
)
from fleet_guardian_mcp.observability import get_logger

logger = get_logger(__name__)


class FleetGuardianAPIError(Exception):
    """Raised when the upstream REST API returns an error."""

    def __init__(self, message: str, status_code: int | None = None, path: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.path = path


class FleetGuardianRESTClient:
    """
    Typed client for the Phase 1A device-health REST API.

    Each public method maps to one REST endpoint and returns a validated
    Pydantic model.
    """

    def __init__(
        self,
        base_url: HttpUrl | str,
        api_key: str,
        timeout: float = 10.0,
        max_connections: int = 20,
    ) -> None:
        # httpx wants a string, not pydantic HttpUrl
        self._base_url = str(base_url).rstrip("/")
        self._client = httpx.AsyncClient(
            timeout=timeout,
            limits=httpx.Limits(max_connections=max_connections),
            headers={
                "x-api-key": api_key,
                "User-Agent": "fleet-guardian-mcp/1.0",
                "Accept": "application/json",
            },
        )

    async def aclose(self) -> None:
        """Close the underlying HTTP connection pool."""
        await self._client.aclose()

    async def __aenter__(self) -> FleetGuardianRESTClient:
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.aclose()

    # ------------------------------------------------------------------ #
    # Internal helpers                                                   #
    # ------------------------------------------------------------------ #

    async def _get_json(self, path: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        """Internal: GET path, return JSON or raise FleetGuardianAPIError."""
        url = f"{self._base_url}{path}"
        log = logger.bind(upstream_path=path)

        try:
            resp = await self._client.get(url, params=params)
        except httpx.TimeoutException as exc:
            log.warning("upstream_timeout", error=str(exc))
            raise FleetGuardianAPIError(f"Upstream timeout: {exc}", path=path) from exc
        except httpx.RequestError as exc:
            log.warning("upstream_network_error", error=str(exc))
            raise FleetGuardianAPIError(f"Network error: {exc}", path=path) from exc

        if resp.status_code >= 400:
            log.warning(
                "upstream_error",
                status_code=resp.status_code,
                body=resp.text[:200],
            )
            raise FleetGuardianAPIError(
                f"Upstream returned {resp.status_code}: {resp.text[:200]}",
                status_code=resp.status_code,
                path=path,
            )

        log.debug("upstream_success", status_code=resp.status_code)
        return resp.json()  # type: ignore[no-any-return]

    # ------------------------------------------------------------------ #
    # Public typed endpoints                                             #
    # ------------------------------------------------------------------ #

    async def get_device(self, serial_number: str) -> Device:
        """GET /device/{serial}/health"""
        data = await self._get_json(f"/device/{serial_number}/health")
        return Device.model_validate(data)

    async def list_degraded(self, threshold: int, limit: int = 100) -> DegradedDevicesResponse:
        """GET /devices/degraded?threshold=N&limit=M"""
        data = await self._get_json(
            "/devices/degraded",
            params={"threshold": threshold, "limit": limit},
        )
        return DegradedDevicesResponse.model_validate(data)

    async def list_user_devices(self, email: str) -> UserDevicesResponse:
        """GET /users/{email}/devices"""
        data = await self._get_json(f"/users/{email}/devices")
        return UserDevicesResponse.model_validate(data)

    async def list_batch_devices(self, batch_id: str) -> BatchDevicesResponse:
        """GET /batches/{batch_id}/devices"""
        data = await self._get_json(f"/batches/{batch_id}/devices")
        return BatchDevicesResponse.model_validate(data)

    async def office_health_report(self, office: str) -> OfficeHealthReport:
        """GET /offices/{office}/health"""
        data = await self._get_json(f"/offices/{office}/health")
        return OfficeHealthReport.model_validate(data)
