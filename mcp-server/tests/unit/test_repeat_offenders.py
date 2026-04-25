"""
Unit tests for the find_repeat_offenders aggregation logic.

Tests the pure aggregation function in isolation (no HTTP needed).
"""
from __future__ import annotations

from fleet_guardian_mcp.models.device import Device, RamPressure, ComplianceStatus, WarrantyStatus
from fleet_guardian_mcp.tools.find_repeat_offenders import FindRepeatOffenders


def _make_device(
    serial: str,
    user: str,
    history_count: int,
    risk: int = 50,
) -> Device:
    history = [
        {"old_serial": f"SN-OLD-{i}", "replaced_date": "2025-01-01", "reason": "drop"}
        for i in range(history_count)
    ]
    return Device.model_validate({
        "serial_number": serial,
        "device_model": "MacBook Pro 14 M3",
        "purchase_date": "2024-01-01",
        "assigned_to": user,
        "assigned_department": "Engineering",
        "assigned_office": "NYC",
        "risk_score": risk,
        "battery_health_pct": 80,
        "disk_usage_pct": 60,
        "disk_errors_24h": 1,
        "kernel_panics_7d": 0,
        "cpu_temp_avg_c": 60,
        "ram_pressure": RamPressure.NORMAL,
        "os_version": "macOS 15.0",
        "last_seen": "2026-04-24T10:00:00Z",
        "last_health_check": "2026-04-24T10:00:00Z",
        "stolen": False,
        "replacement_history": history,
        "compliance_status": ComplianceStatus.COMPLIANT,
        "warranty_status": WarrantyStatus.ACTIVE,
        "warranty_expires": "2027-01-01",
    })


class TestRepeatOffenderAggregation:
    def test_no_offenders_when_history_below_threshold(self) -> None:
        devices = [
            _make_device("SN-1", "alice@example.com", history_count=1),
            _make_device("SN-2", "bob@example.com", history_count=2),
        ]
        report = FindRepeatOffenders._aggregate(devices, min_replacements=3)
        assert report.offender_count == 0
        assert report.offenders == []

    def test_finds_user_meeting_threshold(self) -> None:
        devices = [
            _make_device("SN-1", "alice@example.com", history_count=4),
            _make_device("SN-2", "bob@example.com", history_count=1),
        ]
        report = FindRepeatOffenders._aggregate(devices, min_replacements=3)
        assert report.offender_count == 1
        assert report.offenders[0].user == "alice@example.com"
        assert report.offenders[0].historical_replacements == 4

    def test_aggregates_history_across_user_devices(self) -> None:
        # Alice has 2 current devices, each with 2 historical = 4 total replacements
        devices = [
            _make_device("SN-1", "alice@example.com", history_count=2),
            _make_device("SN-2", "alice@example.com", history_count=2),
        ]
        report = FindRepeatOffenders._aggregate(devices, min_replacements=3)
        assert report.offender_count == 1
        offender = report.offenders[0]
        assert offender.current_devices == 2
        assert offender.historical_replacements == 4
        assert set(offender.current_serials) == {"SN-1", "SN-2"}

    def test_offenders_sorted_by_history_descending(self) -> None:
        devices = [
            _make_device("SN-1", "alice@example.com", history_count=3),
            _make_device("SN-2", "bob@example.com", history_count=5),
            _make_device("SN-3", "charlie@example.com", history_count=4),
        ]
        report = FindRepeatOffenders._aggregate(devices, min_replacements=3)
        assert [o.user for o in report.offenders] == [
            "bob@example.com",        # 5
            "charlie@example.com",    # 4
            "alice@example.com",      # 3
        ]

    def test_collects_all_replacement_reasons(self) -> None:
        devices = [_make_device("SN-1", "alice@example.com", history_count=3)]
        report = FindRepeatOffenders._aggregate(devices, min_replacements=3)
        assert len(report.offenders[0].replacement_reasons) == 3
        # Helper builds all with reason="drop"
        assert all(r == "drop" for r in report.offenders[0].replacement_reasons)

    def test_threshold_in_report(self) -> None:
        report = FindRepeatOffenders._aggregate([], min_replacements=5)
        assert report.min_replacements_threshold == 5
        assert "5+ historical replacements" in report.interpretation
