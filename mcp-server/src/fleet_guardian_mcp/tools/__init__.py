"""
MCP tool implementations.

Each tool is a separate module exposing a single ToolImpl class
(subclass of BaseTool) plus an `INSTANCE` for the registry.
"""

from fleet_guardian_mcp.tools.find_repeat_offenders import FindRepeatOffenders
from fleet_guardian_mcp.tools.get_device_health import GetDeviceHealth
from fleet_guardian_mcp.tools.list_batch_devices import ListBatchDevices
from fleet_guardian_mcp.tools.list_degraded_devices import ListDegradedDevices
from fleet_guardian_mcp.tools.list_user_devices import ListUserDevices
from fleet_guardian_mcp.tools.office_health_report import OfficeHealthReportTool
from fleet_guardian_mcp.tools.recommend_replacement_action import RecommendReplacementAction


def all_tools() -> list:
    """Return one instance of each registered tool."""
    return [
        GetDeviceHealth(),
        ListDegradedDevices(),
        ListUserDevices(),
        ListBatchDevices(),
        OfficeHealthReportTool(),
        FindRepeatOffenders(),
        RecommendReplacementAction(),
    ]
