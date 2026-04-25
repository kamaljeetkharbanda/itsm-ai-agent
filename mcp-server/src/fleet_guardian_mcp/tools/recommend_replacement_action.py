"""
Tool: recommend_replacement_action(serial_number)

INTELLIGENT TOOL - thin wrapper over the policy_engine module. The agent
gets a structured decision (action/approval/urgency/reasoning) instead of
having to compute the policy itself. This makes Agentforce dumber-in-a-good-way:
the agent's job is conversation, not policy interpretation.
"""
from __future__ import annotations

from typing import Any

from fleet_guardian_mcp.services.policy_engine import evaluate_device
from fleet_guardian_mcp.services.rest_client import FleetGuardianRESTClient
from fleet_guardian_mcp.tools.base import BaseTool


class RecommendReplacementAction(BaseTool):
    @property
    def name(self) -> str:
        return "recommend_replacement_action"

    @property
    def description(self) -> str:
        return (
            "INTELLIGENT TOOL: Given a device, return the recommended action "
            "based on Fleet Guardian's risk-band policy. Considers risk_score, "
            "stolen status, replacement history, batch membership, warranty, "
            "and compliance to produce: action (monitor/diagnostic/replace/"
            "block_stolen), approval_required (boolean), urgency, and "
            "human-readable reasoning. Use this to drive agent decision-making "
            "instead of computing the policy in the agent."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "serial_number": {
                    "type": "string",
                    "description": "Device serial number to evaluate",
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
        recommendation = evaluate_device(device)
        return recommendation.model_dump(mode="json")
