"""Tool: get_device_health(serial_number)"""
from __future__ import annotations

from typing import Any

from fleet_guardian_mcp.services.rest_client import FleetGuardianRESTClient
from fleet_guardian_mcp.tools.base import BaseTool


class GetDeviceHealth(BaseTool):
    @property
    def name(self) -> str:
        return "get_device_health"

    @property
    def description(self) -> str:
        return (
            "Get current health status for a single device by its serial number. "
            "Returns risk_score (0-100), battery, disk, kernel panic counts, "
            "thermal data, compliance status, warranty status, and replacement "
            "history if any. Use this whenever a user asks about a specific "
            "device by serial."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "serial_number": {
                    "type": "string",
                    "description": "Device serial number, format SN-XXXXX (e.g., SN-00234)",
                    "pattern": r"^SN-[A-Z0-9]+$",
                },
            },
            "required": ["serial_number"],
            "additionalProperties": False,
        }

    async def execute(
        self,
        args: dict[str, Any],
        rest: FleetGuardianRESTClient,
    ) -> dict[str, Any]:
        serial = args.get("serial_number", "").strip()
        if not serial:
            raise ValueError("serial_number is required")

        device = await rest.get_device(serial)
        return device.model_dump(mode="json")
