"""Unit tests for Universal Service Pack Pydantic v2 schema and flagship packs."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.compiler.registry import ServicePackRegistry
from app.models.service_pack import PackStatus, RuleGroup, RuleLeaf, ServicePack
from app.models.session import CitizenSession, SlotStatus, SlotValue
from app.services.mock_form import generate_mock_form

LIVE_DIR = Path(__file__).resolve().parents[2] / "backend" / "service_packs" / "live"


def _load_pack_dict(filename: str) -> dict:
    return json.loads((LIVE_DIR / filename).read_text(encoding="utf-8"))


def test_flagship_live_packs_validate_and_load() -> None:
    """Ensure tn_dwp.json and tn_inc.json pass strict schema validation and registry load."""
    registry = ServicePackRegistry()
    live_packs = {pack.pack_id: pack for pack in registry.list_live_packs()}
    assert "TN-DWP" in live_packs
    assert "TN-INC" in live_packs

    dwp = live_packs["TN-DWP"]
    inc = live_packs["TN-INC"]
    assert dwp.status == PackStatus.LIVE
    assert inc.status == PackStatus.LIVE
    assert len(dwp.hotwords) <= 50
    assert len(inc.hotwords) <= 50
    assert "applicant_age" in dwp.required_slots
    assert "taluk" in inc.required_slots


def _iter_numeric_leaves(group: RuleGroup):
    """Yield every numeric leaf recursively inside a rule group tree."""
    for child in group.children:
        if isinstance(child, RuleGroup):
            yield from _iter_numeric_leaves(child)
        elif isinstance(child, RuleLeaf) and isinstance(child.value, (int, float)):
            yield child


def test_numeric_thresholds_spot_check_flags() -> None:
    """Verify verified statutory thresholds are marked false while unverified remain true."""
    leaf_flags: dict[str, bool] = {}
    for filename in ("tn_dwp.json", "tn_inc.json"):
        pack = ServicePack.model_validate(_load_pack_dict(filename))
        assert isinstance(pack.metadata.get("needs_human_spot_check"), bool)
        for leaf in _iter_numeric_leaves(pack.eligibility_rules.inclusion):
            flag = leaf.metadata.get("needs_human_spot_check")
            assert isinstance(flag, bool), (
                f"{pack.pack_id}:{leaf.rule_id} missing boolean needs_human_spot_check"
            )
            leaf_flags[leaf.rule_id] = flag

    assert leaf_flags["TN-DWP-AGE-MIN"] is False
    assert leaf_flags["TN-DWP-FIXED-ASSETS-CAP"] is False
    assert leaf_flags["TN-DWP-INCOME-CAP"] is True
    assert leaf_flags["TN-INC-AGE-MIN"] is True
    assert leaf_flags["TN-INC-NON-NEGATIVE-INCOME"] is False

    dwp = _load_pack_dict("tn_dwp.json")
    doc_ids = {d["doc_id"] for d in dwp["document_graph"]["documents"]}
    assert "DOC-DESTITUTE-WIDOW-CERT" in doc_ids
    benefit = dwp["metadata"]["numeric_thresholds_requiring_spot_check"]["BENEFIT-AMOUNT-REFERENCE"]
    assert benefit["monthly_pension_inr"] == 1000
    assert benefit["needs_human_spot_check"] is False


def test_schema_rejects_unknown_citation_and_undeclared_slot() -> None:
    """Cross-reference validator must reject unknown citation_id or undeclared slot names."""
    bad_citation = _load_pack_dict("tn_inc.json")
    bad_citation["eligibility_rules"]["inclusion"]["children"][0]["citation_id"] = "UNKNOWN-CIT"
    with pytest.raises(ValidationError, match="unknown citation_id"):
        ServicePack.model_validate(bad_citation)

    bad_slot = _load_pack_dict("tn_inc.json")
    bad_slot["eligibility_rules"]["inclusion"]["children"][0]["slot"] = "nonexistent_slot"
    with pytest.raises(ValidationError, match="undeclared slot"):
        ServicePack.model_validate(bad_slot)


def test_schema_rejects_missing_draft_watermark_and_overlimit_hotwords() -> None:
    """Mock form must require draft watermark and hotwords must cap at 50."""
    bad_watermark = _load_pack_dict("tn_inc.json")
    bad_watermark["mock_form_schema"]["draft_watermark"] = "OFFICIAL SUBMISSION"
    with pytest.raises(ValidationError, match="DRAFT"):
        ServicePack.model_validate(bad_watermark)

    too_many_hotwords = _load_pack_dict("tn_inc.json")
    too_many_hotwords["hotwords"] = [f"term_{i}" for i in range(51)]
    with pytest.raises(ValidationError):
        ServicePack.model_validate(too_many_hotwords)


def test_mock_form_masks_aadhaar_last4_and_keeps_watermark() -> None:
    """Verify generate_mock_form preserves watermark and masks last4 fields."""
    pack = ServicePack.model_validate(_load_pack_dict("tn_dwp.json"))
    session = CitizenSession(
        session_id="sess-01",
        slots={
            "applicant_name": SlotValue(name="applicant_name", value="Lakshmi", status=SlotStatus.CONFIRMED),
            "applicant_age": SlotValue(name="applicant_age", value=45, status=SlotStatus.CONFIRMED),
            "district": SlotValue(name="district", value="Madurai", status=SlotStatus.CONFIRMED),
            "annual_household_income": SlotValue(
                name="annual_household_income", value=60000, status=SlotStatus.CONFIRMED
            ),
            "aadhaar_last4": SlotValue(name="aadhaar_last4", value="9012", status=SlotStatus.CONFIRMED),
        },
    )
    form = generate_mock_form(session, pack)
    assert "DRAFT" in form["watermark"]
    assert "NOT OFFICIALLY SUBMITTED" in form["watermark"]
    aadhaar_field = next(f for f in form["fields"] if f["slot_name"] == "aadhaar_last4")
    assert aadhaar_field["value"] == "XXXX-XXXX-9012"
