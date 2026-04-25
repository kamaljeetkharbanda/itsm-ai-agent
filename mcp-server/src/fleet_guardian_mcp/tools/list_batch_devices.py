"""Tool: list_batch_devices(batch_id)"""
from __future__ import annotations

from typing import Any

from fleet_guardian_mcp.services.rest_client import FleetGuardianRESTClient
from fleet_guardian_mcp.tools.base import BaseTool


class ListBatchDevices(BaseTool):
    @property
    def name(self) -> str:
        return "list_batch_devices"

    @property
    def description(self) -> str:
        return (
            "List all devices belonging to a known-bad manufacturing batch. "
            "Use this to assess scope of a batch-level defect (e.g., thermal "
            "runaway in BATCH-2024-Q3-DELL, keyboard failure in "
            "BATCH-2024-Q1-MACBOOK). Returns devices regardless of current "
            "risk_score - all batch members should be flagged for inspection."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "batch_id": {
                    "type": "string",
                    "description": "Batch identifier (e.g., BATCH-2024-Q3-DELL)",
                    "minLength": 1,
                },
            },
            "required": ["batch_id"],
            "additionalProperties": False,
        }

    async def execute(
        self,
        args: dict[str, Any],
        rest: FleetGuardianRESTClient,
    ) -> dict[str, Any]:
        batch_id = args.get("batch_id", "").strip()
        if not batch_id:
            raise ValueError("batch_id is required")

        result = await rest.list_batch_devices(batch_id)
        return result.model_dump(mode="json")
