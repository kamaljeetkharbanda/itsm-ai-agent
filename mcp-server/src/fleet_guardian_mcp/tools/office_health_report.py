"""Tool: office_health_report(office)"""
from __future__ import annotations

from typing import Any

from fleet_guardian_mcp.services.rest_client import FleetGuardianRESTClient
from fleet_guardian_mcp.tools.base import BaseTool

VALID_OFFICES = {
    "NYC", "SF", "Austin", "London", "Singapore", "Tokyo",
    "Remote-US", "Remote-EMEA",
}


class OfficeHealthReportTool(BaseTool):
    @property
    def name(self) -> str:
        return "office_health_report"

    @property
    def description(self) -> str:
        return (
            "Generate a regional health summary for a specific office. "
            "Returns total devices, average risk_score, degraded count "
            "(risk >= 75), critical count (risk >= 90), stolen count, and "
            "10 sample devices. Use this to detect geographic patterns "
            "(thermal clusters, regional batch issues, etc.)."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "office": {
                    "type": "string",
                    "enum": sorted(VALID_OFFICES),
                    "description": "Office name. Valid values: NYC, SF, Austin, London, Singapore, Tokyo, Remote-US, Remote-EMEA",
                },
            },
            "required": ["office"],
            "additionalProperties": False,
        }

    async def execute(
        self,
        args: dict[str, Any],
        rest: FleetGuardianRESTClient,
    ) -> dict[str, Any]:
        office = args.get("office", "").strip()
        if not office:
            raise ValueError("office is required")
        if office not in VALID_OFFICES:
            raise ValueError(
                f"office must be one of: {sorted(VALID_OFFICES)}"
            )

        result = await rest.office_health_report(office)
        return result.model_dump(mode="json")
