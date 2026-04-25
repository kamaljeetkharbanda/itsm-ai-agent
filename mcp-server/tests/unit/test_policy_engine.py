"""
Unit tests for the policy engine.

Pure logic tests - no HTTP, no AWS, no fixtures beyond the auto-env one.
Each test exercises one branch of the decision tree, verifying that
risk-band -> action -> approval mapping is correct.
"""
from __future__ import annotations

import pytest

from fleet_guardian_mcp.models.device import (
    ComplianceStatus,
    Device,
    RamPressure,
    StolenStatus,
    WarrantyStatus,
)
from fleet_guardian_mcp.models.recommendations import (
    ApprovalType,
    RecommendedAction,
    Urgency,
)
from fleet_guardian_mcp.services.policy_engine import evaluate_device


def _make_device(**overrides) -> Device:
    """Helper: build a healthy baseline device, allow overrides."""
    base = {
        "serial_number": "SN-00001",
        "device_model": "MacBook Pro 14 M3",
        "purchase_date": "2024-01-01",
        "assigned_to": "test.user@corp.example",
        "assigned_department": "Engineering",
        "assigned_office": "NYC",
        "risk_score": 20,
        "battery_health_pct": 95,
        "disk_usage_pct": 50,
        "disk_errors_24h": 0,
        "kernel_panics_7d": 0,
        "cpu_temp_avg_c": 55,
        "ram_pressure": RamPressure.LOW,
        "os_version": "macOS 15.1",
        "last_seen": "2026-04-24T10:00:00Z",
        "last_health_check": "2026-04-24T10:00:00Z",
        "stolen": False,
        "stolen_status": None,
        "stolen_reported_date": None,
        "replacement_history": [],
        "known_bad_batch_id": None,
        "compliance_status": ComplianceStatus.COMPLIANT,
        "warranty_status": WarrantyStatus.ACTIVE,
        "warranty_expires": "2027-01-01",
    }
    base.update(overrides)
    return Device.model_validate(base)


class TestRiskBands:
    """Risk-score -> action mapping."""

    def test_healthy_band_returns_monitor(self) -> None:
        rec = evaluate_device(_make_device(risk_score=20))
        assert rec.action == RecommendedAction.MONITOR
        assert rec.urgency == Urgency.LOW
        assert rec.approval_required is False
        assert rec.approval_type == ApprovalType.NONE

    def test_warning_band_still_monitor(self) -> None:
        rec = evaluate_device(_make_device(risk_score=55))
        assert rec.action == RecommendedAction.MONITOR

    def test_diagnostic_band_returns_diagnostic(self) -> None:
        rec = evaluate_device(_make_device(risk_score=70))
        assert rec.action == RecommendedAction.DIAGNOSTIC
        assert rec.urgency == Urgency.MEDIUM
        assert rec.approval_required is False

    def test_replacement_band_requires_manager(self) -> None:
        rec = evaluate_device(_make_device(risk_score=80))
        assert rec.action == RecommendedAction.REPLACE
        assert rec.urgency == Urgency.HIGH
        assert rec.approval_required is True
        assert rec.approval_type == ApprovalType.MANAGER_APPROVAL_REQUIRED

    def test_critical_band_post_hoc_review(self) -> None:
        rec = evaluate_device(_make_device(risk_score=95))
        assert rec.action == RecommendedAction.REPLACE
        assert rec.urgency == Urgency.CRITICAL
        assert rec.approval_type == ApprovalType.POST_HOC_REVIEW

    @pytest.mark.parametrize(
        "score,expected_action",
        [
            (0, RecommendedAction.MONITOR),
            (60, RecommendedAction.MONITOR),
            (61, RecommendedAction.DIAGNOSTIC),
            (75, RecommendedAction.DIAGNOSTIC),
            (76, RecommendedAction.REPLACE),
            (89, RecommendedAction.REPLACE),
            (90, RecommendedAction.REPLACE),
            (100, RecommendedAction.REPLACE),
        ],
    )
    def test_band_boundaries(self, score: int, expected_action: RecommendedAction) -> None:
        rec = evaluate_device(_make_device(risk_score=score))
        assert rec.action == expected_action


class TestStolenOverride:
    """Stolen flag overrides risk-band logic regardless of score."""

    def test_stolen_low_risk_blocks(self) -> None:
        rec = evaluate_device(_make_device(
            risk_score=10,
            stolen=True,
            stolen_status=StolenStatus.REPORTED_ACTIVE,
        ))
        assert rec.action == RecommendedAction.BLOCK_STOLEN
        assert rec.urgency == Urgency.CRITICAL
        assert rec.approval_type == ApprovalType.SECURITY_APPROVAL

    def test_stolen_high_risk_still_blocks(self) -> None:
        rec = evaluate_device(_make_device(
            risk_score=95,
            stolen=True,
            stolen_status=StolenStatus.REPORTED_PENDING,
        ))
        assert rec.action == RecommendedAction.BLOCK_STOLEN
        # Stolen path doesn't include batch/warranty contextual flags
        assert rec.contextual_flags == []


class TestContextualFlags:
    """Additional considerations that augment but don't override the action."""

    def test_repeat_offender_flag(self) -> None:
        # 3+ historical replacements
        history = [
            {"old_serial": f"SN-OLD-{i}", "replaced_date": "2025-01-01", "reason": "screen_cracked"}
            for i in range(4)
        ]
        rec = evaluate_device(_make_device(risk_score=80, replacement_history=history))
        assert any("4 historical replacements" in f for f in rec.contextual_flags)

    def test_no_repeat_offender_flag_below_threshold(self) -> None:
        history = [
            {"old_serial": "SN-OLD-1", "replaced_date": "2025-01-01", "reason": "battery"},
        ]
        rec = evaluate_device(_make_device(risk_score=80, replacement_history=history))
        assert not any("historical replacements" in f for f in rec.contextual_flags)

    def test_bad_batch_flag(self) -> None:
        rec = evaluate_device(_make_device(
            risk_score=80,
            known_bad_batch_id="BATCH-2024-Q3-DELL",
        ))
        assert any("BATCH-2024-Q3-DELL" in f for f in rec.contextual_flags)
        assert rec.device_summary.in_bad_batch is True

    def test_warranty_expiring_flag(self) -> None:
        rec = evaluate_device(_make_device(
            risk_score=80,
            warranty_status=WarrantyStatus.EXPIRING_SOON,
        ))
        assert any("Warranty expiring" in f for f in rec.contextual_flags)

    def test_warranty_expired_flag(self) -> None:
        rec = evaluate_device(_make_device(
            risk_score=80,
            warranty_status=WarrantyStatus.EXPIRED,
        ))
        assert any("Warranty expired" in f for f in rec.contextual_flags)

    def test_out_of_compliance_flag(self) -> None:
        rec = evaluate_device(_make_device(
            risk_score=80,
            compliance_status=ComplianceStatus.OUT_OF_COMPLIANCE,
        ))
        assert any("out of security compliance" in f for f in rec.contextual_flags)

    def test_multiple_flags_compose(self) -> None:
        history = [
            {"old_serial": f"SN-OLD-{i}", "replaced_date": "2025-01-01", "reason": "drop"}
            for i in range(3)
        ]
        rec = evaluate_device(_make_device(
            risk_score=85,
            replacement_history=history,
            known_bad_batch_id="BATCH-X",
            warranty_status=WarrantyStatus.EXPIRING_SOON,
        ))
        # All 3 flags should be present
        assert len(rec.contextual_flags) == 3


class TestDeviceSummary:
    """The DeviceSummary block in the recommendation captures key facts."""

    def test_summary_captures_user_and_office(self) -> None:
        rec = evaluate_device(_make_device(
            risk_score=80,
            assigned_to="alice@corp.example",
            assigned_office="London",
        ))
        assert rec.device_summary.user == "alice@corp.example"
        assert rec.device_summary.office == "London"

    def test_summary_historical_replacement_count(self) -> None:
        history = [
            {"old_serial": f"SN-{i}", "replaced_date": "2025-01-01", "reason": "x"}
            for i in range(5)
        ]
        rec = evaluate_device(_make_device(replacement_history=history))
        assert rec.device_summary.historical_replacements == 5
