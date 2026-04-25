"""Tool: list_user_devices(email)"""
from __future__ import annotations

from typing import Any

from fleet_guardian_mcp.services.rest_client import FleetGuardianRESTClient
from fleet_guardian_mcp.tools.base import BaseTool


class ListUserDevices(BaseTool):
    @property
    def name(self) -> str:
        return "list_user_devices"

    @property
    def description(self) -> str:
        return (
            "List all devices currently assigned to a specific user. "
            "Includes replacement_history field showing prior replacements - "
            "use this to detect repeat replacement patterns (3+ replacements "
            "in 12 months may indicate user-caused damage rather than "
            "hardware fault)."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "email": {
                    "type": "string",
                    "format": "email",
                    "description": "User's corporate email address",
                },
            },
            "required": ["email"],
            "additionalProperties": False,
        }

    async def execute(
        self,
        args: dict[str, Any],
        rest: FleetGuardianRESTClient,
    ) -> dict[str, Any]:
        email = args.get("email", "").strip()
        if not email or "@" not in email:
            raise ValueError("email must be a valid email address")

        result = await rest.list_user_devices(email)
        return result.model_dump(mode="json")
