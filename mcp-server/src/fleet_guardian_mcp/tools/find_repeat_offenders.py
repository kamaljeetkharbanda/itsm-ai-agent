"""
Tool: find_repeat_offenders(min_replacements)

INTELLIGENT TOOL - aggregates across multiple devices to surface users
with multiple historical replacements. This kind of cross-device reasoning
becomes one MCP call instead of N round-trips from the agent.
"""
from __future__ import annotations

from typing import Any

from fleet_guardian_mcp.models.device import Device
from fleet_guardian_mcp.models.recommendations import (
    RepeatOffenderRecord,
    RepeatOffendersReport,
)
from fleet_guardian_mcp.services.rest_client import FleetGuardianRESTClient
from fleet_guardian_mcp.tools.base import BaseTool


class FindRepeatOffenders(BaseTool):
    @property
    def name(self) -> str:
        return "find_repeat_offenders"

    @property
    def description(self) -> str:
        return (
            "INTELLIGENT TOOL: Identify users with multiple historical device "
            "replacements. Combines degraded-device listing with "
            "replacement_history analysis to surface users who may need "
            "additional support, training, or device-care coaching - rather "
            "than just another replacement. Returns users with N+ historical "
            "replacements ranked by total count."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "min_replacements": {
                    "type": "integer",
                    "minimum": 2,
                    "maximum": 10,
                    "default": 3,
                    "description": "Minimum historical replacements to flag a user. Default 3.",
                },
            },
            "required": [],
            "additionalProperties": False,
        }

    async def execute(
        self,
        args: dict[str, Any],
        rest: FleetGuardianRESTClient,
    ) -> dict[str, Any]:
        min_replacements = int(args.get("min_replacements", 3))
        if not 2 <= min_replacements <= 10:
            raise ValueError("min_replacements must be between 2 and 10")

        # Pull a wide net of devices - threshold 0 returns up to limit results
        listing = await rest.list_degraded(threshold=0, limit=500)
        report = self._aggregate(listing.devices, min_replacements)
        return report.model_dump(mode="json")

    @staticmethod
    def _aggregate(devices: list[Device], min_replacements: int) -> RepeatOffendersReport:
        """Pure aggregation logic - extracted for unit testing."""
        user_stats: dict[str, dict[str, Any]] = {}

        for d in devices:
            email = d.assigned_to
            history_len = len(d.replacement_history)

            if email not in user_stats:
                user_stats[email] = {
                    "user": email,
                    "current_devices": 0,
                    "historical_replacements": 0,
                    "current_serials": [],
                    "replacement_reasons": [],
                }

            user_stats[email]["current_devices"] += 1
            user_stats[email]["historical_replacements"] += history_len
            user_stats[email]["current_serials"].append(d.serial_number)
            user_stats[email]["replacement_reasons"].extend(
                h.reason for h in d.replacement_history
            )

        offenders = [
            RepeatOffenderRecord(**stats)
            for stats in user_stats.values()
            if stats["historical_replacements"] >= min_replacements
        ]
        offenders.sort(key=lambda o: o.historical_replacements, reverse=True)

        return RepeatOffendersReport(
            min_replacements_threshold=min_replacements,
            offender_count=len(offenders),
            offenders=offenders,
            interpretation=(
                f"Users with {min_replacements}+ historical replacements - consider "
                "device-care coaching, accessory upgrades (cases, screen protectors), "
                "or assignment review before approving another replacement."
            ),
        )
