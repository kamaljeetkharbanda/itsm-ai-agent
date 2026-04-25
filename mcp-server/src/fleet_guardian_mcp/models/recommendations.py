"""
Pydantic models for policy decisions returned by the recommend_replacement_action tool.

Keeping these strongly typed lets the agent (and downstream MuleSoft Process API)
consume well-defined contracts rather than free-form strings.
"""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class RecommendedAction(str, Enum):
    """The policy engine's decision on what to do with the device."""
    MONITOR = "monitor"
    DIAGNOSTIC = "diagnostic"
    REPLACE = "replace"
    BLOCK_STOLEN = "block_stolen"


class Urgency(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ApprovalType(str, Enum):
    NONE = "none"
    MANAGER_APPROVAL_REQUIRED = "manager_approval_required"
    POST_HOC_REVIEW = "post_hoc_review"
    SECURITY_APPROVAL = "security_approval"


class DeviceSummary(BaseModel):
    """Trimmed device fields included in the recommendation response."""
    model_config = ConfigDict(extra="ignore")

    model: str
    user: str
    office: str
    warranty: str
    in_bad_batch: bool
    historical_replacements: int
    stolen_status: Optional[str] = None


class ActionRecommendation(BaseModel):
    """The structured output of the recommend_replacement_action tool."""
    model_config = ConfigDict(extra="ignore")

    serial_number: str
    action: RecommendedAction
    approval_required: bool
    approval_type: ApprovalType
    urgency: Urgency
    risk_score: int = Field(ge=0, le=100)
    reasoning: str
    contextual_flags: list[str] = Field(default_factory=list)
    device_summary: DeviceSummary


class RepeatOffenderRecord(BaseModel):
    """One user's repeat-replacement record."""
    model_config = ConfigDict(extra="ignore")

    user: str
    current_devices: int = Field(ge=0)
    historical_replacements: int = Field(ge=0)
    current_serials: list[str] = Field(default_factory=list)
    replacement_reasons: list[str] = Field(default_factory=list)


class RepeatOffendersReport(BaseModel):
    """Output of find_repeat_offenders tool."""
    model_config = ConfigDict(extra="ignore")

    min_replacements_threshold: int
    offender_count: int = Field(ge=0)
    offenders: list[RepeatOffenderRecord] = Field(default_factory=list)
    interpretation: str
