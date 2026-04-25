"""
Pytest fixtures shared across unit tests.

These let tests run WITHOUT needing AWS credentials, real API URLs, or
network access. Production-grade tests should never reach beyond their
process boundary.
"""
from __future__ import annotations

import os

import pytest


@pytest.fixture(autouse=True)
def _set_required_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Auto-applied to every test: provide minimum env for Settings to load."""
    monkeypatch.setenv("FLEET_GUARDIAN_API_URL", "https://test.example.com/prod")
    monkeypatch.setenv("FLEET_GUARDIAN_API_KEY", "test-api-key-do-not-use")
    monkeypatch.setenv("FLEET_GUARDIAN_LOG_LEVEL", "WARNING")
    monkeypatch.setenv("FLEET_GUARDIAN_ENABLE_XRAY", "false")
