"""Watermarked draft application form and CSC/e-Sevai operator handoff generator (RQ-07)."""

from typing import Any

from app.core.doc_graph import DocumentPlan
from app.core.policy_guard import PolicyGuard
from app.core.rule_engine import RuleEvaluationResult
from app.models.service_pack import ServicePack
from app.models.session import CitizenSession

DRAFT_WATERMARK = "DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED"
_GUARD = PolicyGuard()


def _mask_field(value: Any, mode: str) -> Any:
    """Apply field-level non-PII masking rules."""
    if value is None:
        return None
    if mode == "redact_always":
        return "[REDACTED]"
    if mode == "mask_last4":
        digits = "".join(ch for ch in str(value) if ch.isdigit())
        if len(digits) >= 4:
            return f"XXXX-XXXX-{digits[-4:]}"
        return "XXXX"
    if isinstance(value, str):
        sanitized, _ = _GUARD.redact_pii(value)
        return sanitized
    return value


def generate_mock_form(
    session: CitizenSession,
    pack: ServicePack,
    *,
    eligibility: RuleEvaluationResult | None = None,
    doc_plan: DocumentPlan | None = None,
) -> dict[str, Any]:
    """Generate a bilingual watermarked draft form and e-Sevai/CSC operator handoff card."""
    fields: list[dict[str, Any]] = []
    for field_spec in pack.mock_form_schema.fields:
        slot = session.slots.get(field_spec.slot_name)
        raw_val = slot.value if slot is not None else None
        fields.append(
            {
                "field_id": field_spec.field_id,
                "slot_name": field_spec.slot_name,
                "label_en": field_spec.label_en,
                "label_ta": field_spec.label_ta,
                "label_hi": field_spec.label_hi,
                "value": _mask_field(raw_val, field_spec.pii_masking),
                "required": field_spec.required,
            }
        )

    operator_handoff_card: dict[str, Any] = {
        "scheme_code": pack.pack_id,
        "portal_name": pack.referrals.portal_name,
        "portal_url": pack.referrals.portal_url,
        "service_center_type": pack.referrals.service_center_type,
        "instructions_en": pack.referrals.csc_esevai_instructions_en,
        "instructions_ta": pack.referrals.csc_esevai_instructions_ta,
        "instructions_hi": pack.referrals.csc_esevai_instructions_hi,
        "helpline_numbers": [h.model_dump() for h in pack.referrals.helpline_numbers],
        "grievance_paths": [g.model_dump() for g in pack.referrals.grievance_paths],
        "proxy_caller": session.proxy_mode,
        "eligibility_verdict": eligibility.verdict.value if eligibility else "UNKNOWN",
        "citations": eligibility.citations if eligibility else [],
        "required_documents": [
            {
                "doc_id": d.doc_id,
                "name_en": d.name_en,
                "name_ta": d.name_ta,
                "name_hi": d.name_hi,
                "accepted_formats": d.accepted_formats,
            }
            for d in (doc_plan.required_documents if doc_plan else [])
        ],
        "warnings": [
            {
                "warning_id": w.warning_id,
                "severity": w.severity,
                "message_en": w.message_en,
                "remediation_en": w.remediation_en,
            }
            for w in (doc_plan.warnings if doc_plan else [])
        ],
    }

    return {
        "watermark": pack.mock_form_schema.draft_watermark or DRAFT_WATERMARK,
        "official_submission": False,
        "form_id": pack.mock_form_schema.form_id,
        "pack_id": pack.pack_id,
        "scheme_name_en": pack.name_en,
        "scheme_name_ta": pack.name_ta,
        "scheme_name_hi": pack.name_hi,
        "session_id": session.session_id,
        "fields": fields,
        "operator_handoff_card": operator_handoff_card,
        "referrals": pack.referrals.model_dump(),
    }
