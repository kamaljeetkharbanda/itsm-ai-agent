"""
Pydantic models for device records as returned by the Phase 1A REST API.

These models serve two purposes:
1. Runtime validation - reject malformed responses from upstream REST API
2. Type safety - tool implementations work with typed objects, not raw dicts

The shape mirrors the seed_devices.py output exactly.
"""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class StolenStatus(str, Enum):
    """Lifecycle states for stolen devices."""
    REPORTED_PENDING = "reported_pending"
    REPORTED_ACTIVE = "reported_active"
    RECOVERED = "recovered"
    WRITTEN_OFF = "written_off"


class WarrantyStatus(str, Enum):
    ACTIVE = "active"
    EXPIRING_SOON = "expiring_soon"
    EXPIRED = "expired"


class ComplianceStatus(str, Enum):
    COMPLIANT = "compliant"
    PENDING_UPDATE = "pending_update"
    OUT_OF_COMPLIANCE = "out_of_compliance"


class RamPressure(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class ReplacementHistoryEntry(BaseModel):
    """A single past device replacement for a user."""
    model_config = ConfigDict(extra="ignore")

    old_serial: str
    replaced_date: str  # ISO date string
    reason: str


class Device(BaseModel):
    """A device record as returned by the REST API."""
    model_config = ConfigDict(extra="allow")  # tolerate forward-compatible new fields

    # Identity
    serial_number: str
    device_model: str
    purchase_date: str  # ISO date

    # Assignment
    assigned_to: str
    assigned_department: str
    assigned_office: str

    # Health metrics
    risk_score: int = Field(ge=0, le=100)
    battery_health_pct: int = Field(ge=0, le=100)
    disk_usage_pct: int = Field(ge=0, le=100)
    disk_errors_24h: int = Field(ge=0)
    kernel_panics_7d: int = Field(ge=0)
    cpu_temp_avg_c: int
    ram_pressure: RamPressure
    os_version: str
    last_seen: str
    last_health_check: str

    # Security / lifecycle
    stolen: bool
    stolen_status: Optional[StolenStatus] = None
    stolen_reported_date: Optional[str] = None

    # History / batch
    replacement_history: list[ReplacementHistoryEntry] = Field(default_factory=list)
    known_bad_batch_id: Optional[str] = None

    # Compliance / warranty
    compliance_status: ComplianceStatus
    warranty_status: WarrantyStatus
    warranty_expires: str


class DeviceListResponse(BaseModel):
    """Response shape for endpoints that return device collections."""
    model_config = ConfigDict(extra="allow")

    count: int = Field(ge=0)
    devices: list[Device] = Field(default_factory=list)


class DegradedDevicesResponse(DeviceListResponse):
    threshold: int = Field(ge=0, le=100)


class UserDevicesResponse(DeviceListResponse):
    user: str


class BatchDevicesResponse(DeviceListResponse):
    batch_id: str


class OfficeHealthReport(BaseModel):
    """Aggregated regional health summary."""
    model_config = ConfigDict(extra="allow")

    office: str
    device_count: int = Field(ge=0)
    avg_risk_score: float
    degraded_count: int = Field(ge=0)
    critical_count: int = Field(ge=0)
    stolen_count: int = Field(ge=0)
    sample_devices: list[Device] = Field(default_factory=list)
