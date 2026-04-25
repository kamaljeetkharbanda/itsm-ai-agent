"""
Policy engine for Fleet Guardian.

Encodes the risk-band -> action mapping as pure, testable logic.
Separated from the tool layer so it can be unit-tested without HTTP / mocks.

Risk bands and approval gates (matches functional spec):
  stolen flag    -> block_stolen + Security approval
  90-100         -> replace, post-hoc review
  76-89          -> replace, manager approval required
  61-75          -> diagnostic (deep diagnostic agent in Phase 2)
  0-60           -> monitor (no action)

Contextual flags add to reasoning but don't override the band:
  - 3+ historical replacements
  - Member of known-bad batch
  - Warranty expiring or expired
"""
from __future__ import annotations

from fleet_guardian_mcp.models.device import Device
from fleet_guardian_mcp.models.recommendations import (
    ActionRecommendation,
    ApprovalType,
    DeviceSummary,
    RecommendedAction,
    Urgency,
)


REPEAT_OFFENDER_THRESHOLD = 3


def evaluate_device(device: Device) -> ActionRecommendation:
    """
    Apply Fleet Guardian's risk-band policy to a single device.

    Pure function: same input -> same output, no side effects, no I/O.
    """
    contextual_flags: list[str] = []

    # Branch 1: stolen overrides everything
    if device.stolen:
        return ActionRecommendation(
            serial_number=device.serial_number,
            action=RecommendedAction.BLOCK_STOLEN,
            approval_required=True,
            approval_type=ApprovalType.SECURITY_APPROVAL,
            urgency=Urgency.CRITICAL,
            risk_score=device.risk_score,
            reasoning=(
                f"Device flagged stolen (status: {device.stolen_status or 'unknown'}). "
                "Immediate block. Open Security Incident in ServiceNow. "
                "Do NOT initiate replacement until security clears the case."
            ),
            contextual_flags=[],
            device_summary=_summarize(device),
        )

    # Branch 2: risk-band evaluation
    risk = device.risk_score

    if risk >= 90:
        action = RecommendedAction.REPLACE
        approval = ApprovalType.POST_HOC_REVIEW
        urgency = Urgency.CRITICAL
        base_reasoning = (
            f"Risk score {risk} is critical. Replacement recommended immediately. "
            "Manager will be notified for post-hoc review."
        )
    elif risk >= 76:
        action = RecommendedAction.REPLACE
        approval = ApprovalType.MANAGER_APPROVAL_REQUIRED
        urgency = Urgency.HIGH
        base_reasoning = (
            f"Risk score {risk} indicates replacement candidate. Manager approval "
            "required before initiating replacement workflow."
        )
    elif risk >= 61:
        action = RecommendedAction.DIAGNOSTIC
        approval = ApprovalType.NONE
        urgency = Urgency.MEDIUM
        base_reasoning = (
            f"Risk score {risk} is in the diagnostic band. Deep diagnostic agent "
            "should investigate before recommending replacement vs. repair."
        )
    else:
        action = RecommendedAction.MONITOR
        approval = ApprovalType.NONE
        urgency = Urgency.LOW
        base_reasoning = (
            f"Risk score {risk} is within healthy range. Continue monitoring; "
            "no action required."
        )

    # Contextual flags (additive to reasoning)
    history_count = len(device.replacement_history)
    if history_count >= REPEAT_OFFENDER_THRESHOLD:
        contextual_flags.append(
            f"User has {history_count} historical replacements - consider "
            "repeat-offender review and device-care coaching."
        )

    if device.known_bad_batch_id:
        contextual_flags.append(
            f"Device is in known-bad batch {device.known_bad_batch_id} - "
            "batch-level remediation recommended."
        )

    if device.warranty_status.value == "expiring_soon":
        contextual_flags.append(
            "Warranty expiring soon - replace before warranty lapse for cost savings."
        )
    elif device.warranty_status.value == "expired":
        contextual_flags.append(
            "Warranty expired - replacement will be out-of-pocket."
        )

    if device.compliance_status.value == "out_of_compliance":
        contextual_flags.append(
            "Device is out of security compliance - prioritize remediation."
        )

    reasoning = base_reasoning
    if contextual_flags:
        reasoning += " Additional considerations: " + " ".join(contextual_flags)

    return ActionRecommendation(
        serial_number=device.serial_number,
        action=action,
        approval_required=(approval != ApprovalType.NONE),
        approval_type=approval,
        urgency=urgency,
        risk_score=risk,
        reasoning=reasoning,
        contextual_flags=contextual_flags,
        device_summary=_summarize(device),
    )


def _summarize(device: Device) -> DeviceSummary:
    return DeviceSummary(
        model=device.device_model,
        user=device.assigned_to,
        office=device.assigned_office,
        warranty=device.warranty_status.value,
        in_bad_batch=bool(device.known_bad_batch_id),
        historical_replacements=len(device.replacement_history),
        stolen_status=device.stolen_status.value if device.stolen_status else None,
    )
