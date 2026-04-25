"""
Unit tests for the typed REST client.

Uses pytest-asyncio + httpx's MockTransport to intercept HTTP calls without
actual network. Validates that:
  - URLs are constructed correctly
  - x-api-key header is sent
  - JSON responses are validated against Pydantic models
  - Errors are raised as FleetGuardianAPIError with correct metadata
"""
from __future__ import annotations

import httpx
import pytest

from fleet_guardian_mcp.services.rest_client import (
    FleetGuardianAPIError,
    FleetGuardianRESTClient,
)


def _make_client(transport: httpx.MockTransport) -> FleetGuardianRESTClient:
    """Build a client whose underlying httpx instance uses our MockTransport."""
    client = FleetGuardianRESTClient(
        base_url="https://test.example.com/prod",
        api_key="test-key-abc123",
    )
    # Replace the inner httpx client with a mocked one that has same headers
    client._client = httpx.AsyncClient(
        transport=transport,
        headers=client._client.headers,
    )
    return client


class TestGetDevice:
    @pytest.mark.asyncio
    async def test_calls_correct_url_with_api_key(self) -> None:
        captured_request: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            captured_request.append(request)
            return httpx.Response(200, json=_sample_device())

        client = _make_client(httpx.MockTransport(handler))
        async with client:
            await client.get_device("SN-00042")

        assert len(captured_request) == 1
        req = captured_request[0]
        assert str(req.url) == "https://test.example.com/prod/device/SN-00042/health"
        assert req.headers["x-api-key"] == "test-key-abc123"

    @pytest.mark.asyncio
    async def test_returns_validated_device_model(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=_sample_device())

        client = _make_client(httpx.MockTransport(handler))
        async with client:
            device = await client.get_device("SN-00042")

        assert device.serial_number == "SN-00042"
        assert device.risk_score == 50
        assert device.stolen is False

    @pytest.mark.asyncio
    async def test_404_raises_api_error(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(404, json={"error": "not found"})

        client = _make_client(httpx.MockTransport(handler))
        async with client:
            with pytest.raises(FleetGuardianAPIError) as exc_info:
                await client.get_device("SN-99999")

        assert exc_info.value.status_code == 404
        assert "/device/SN-99999/health" in exc_info.value.path

    @pytest.mark.asyncio
    async def test_timeout_raises_api_error(self) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out")

        client = _make_client(httpx.MockTransport(handler))
        async with client:
            with pytest.raises(FleetGuardianAPIError) as exc_info:
                await client.get_device("SN-00042")

        assert "timeout" in str(exc_info.value).lower()


class TestListDegraded:
    @pytest.mark.asyncio
    async def test_passes_threshold_and_limit_as_query_params(self) -> None:
        captured: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            captured.append(request)
            return httpx.Response(200, json={
                "threshold": 85, "count": 0, "devices": [],
            })

        client = _make_client(httpx.MockTransport(handler))
        async with client:
            await client.list_degraded(threshold=85, limit=50)

        assert "threshold=85" in str(captured[0].url)
        assert "limit=50" in str(captured[0].url)


class TestListUserDevices:
    @pytest.mark.asyncio
    async def test_url_construction(self) -> None:
        captured: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            captured.append(request)
            return httpx.Response(200, json={
                "user": "alice@example.com", "count": 0, "devices": [],
            })

        client = _make_client(httpx.MockTransport(handler))
        async with client:
            await client.list_user_devices("alice@example.com")

        assert "users/alice@example.com/devices" in str(captured[0].url)


def _sample_device() -> dict:
    """Minimal valid device payload (matches Pydantic model requirements)."""
    return {
        "serial_number": "SN-00042",
        "device_model": "MacBook Pro 14 M3",
        "purchase_date": "2024-06-01",
        "assigned_to": "test@example.com",
        "assigned_department": "Engineering",
        "assigned_office": "NYC",
        "risk_score": 50,
        "stolen": False,
        "battery_health_pct": 80,
        "disk_usage_pct": 60,
        "disk_errors_24h": 0,
        "kernel_panics_7d": 0,
        "cpu_temp_avg_c": 60,
        "ram_pressure": "normal",
        "os_version": "macOS 15.1",
        "last_seen": "2026-04-24T10:00:00Z",
        "last_health_check": "2026-04-24T10:00:00Z",
        "replacement_history": [],
        "compliance_status": "compliant",
        "warranty_status": "active",
        "warranty_expires": "2027-06-01",
    }
