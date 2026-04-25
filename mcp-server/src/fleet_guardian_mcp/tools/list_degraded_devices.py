"""Tool: list_degraded_devices(threshold, limit)"""
from __future__ import annotations

from typing import Any

from fleet_guardian_mcp.services.rest_client import FleetGuardianRESTClient
from fleet_guardian_mcp.tools.base import BaseTool


class ListDegradedDevices(BaseTool):
    @property
    def name(self) -> str:
        return "list_degraded_devices"

    @property
    def description(self) -> str:
        return (
            "List devices whose risk_score meets or exceeds a threshold. "
            "Use threshold=75 for replacement candidates, threshold=90 for "
            "critical devices needing immediate action. Returns devices "
            "sorted by risk_score descending. Default limit 100."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "threshold": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100,
                    "description": "Minimum risk_score to include. Common values: 75 (replacement candidates), 85 (high), 90 (critical).",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 500,
                    "default": 100,
                    "description": "Maximum results to return. Default 100.",
                },
            },
            "required": ["threshold"],
            "additionalProperties": False,
        }

    async def execute(
        self,
        args: dict[str, Any],
        rest: FleetGuardianRESTClient,
    ) -> dict[str, Any]:
        threshold = int(args.get("threshold", 75))
        limit = int(args.get("limit", 100))

        if not 0 <= threshold <= 100:
            raise ValueError("threshold must be between 0 and 100")
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")

        result = await rest.list_degraded(threshold=threshold, limit=limit)
        return result.model_dump(mode="json")
