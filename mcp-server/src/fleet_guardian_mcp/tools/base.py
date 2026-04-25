"""
Base class for MCP tools.

Defines the contract every tool implements:
  - name, description (advertised to clients via tools/list)
  - input_schema (JSON Schema for arguments)
  - execute(args, rest_client) -> dict (tool body returns JSON)

Keeping each tool in its own module enforces single-responsibility and
makes unit testing trivial.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from fleet_guardian_mcp.services.rest_client import FleetGuardianRESTClient


class BaseTool(ABC):
    """Abstract base for all Fleet Guardian MCP tools."""

    @property
    @abstractmethod
    def name(self) -> str:
        """The tool's stable identifier (advertised to MCP clients)."""

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable description shown to MCP clients during tool discovery."""

    @property
    @abstractmethod
    def input_schema(self) -> dict[str, Any]:
        """JSON Schema describing the tool's expected input arguments."""

    @abstractmethod
    async def execute(
        self,
        args: dict[str, Any],
        rest: FleetGuardianRESTClient,
    ) -> dict[str, Any]:
        """
        Run the tool. Returns a dict that will be JSON-serialized to the client.

        Implementations should:
          - validate args (raise ValueError on bad input)
          - call rest_client methods rather than constructing HTTP requests
          - return JSON-serializable dicts
          - let exceptions propagate (the server layer catches and formats)
        """
