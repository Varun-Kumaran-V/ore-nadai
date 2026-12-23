"""Unit tests for conditional DocumentGraph filtering, warnings, and Step 1 -> Step 2 chaining."""

import json
from pathlib import Path

import pytest

from app.core.doc_graph import DocumentGraph
from app.models.service_pack import ServicePack

LIVE_DIR = Path(__file__).resolve().parents[2] / "backend" / "service_packs" / "live"


@pytest.fixture
def packs() -> dict[str, ServicePack]:
    dwp = ServicePack.model_validate(
        json.loads((LIVE_DIR / "tn_dwp.json").read_text(encoding="utf-8"))
    )
    inc = ServicePack.model_validate(
        json.loads((LIVE_DIR / "tn_inc.json").read_text(encoding="utf-8"))
    )
    return {dwp.pack_id: dwp, inc.pack_id: inc}


def test_conditional_document_filtering(packs: dict[str, ServicePack]) -> None:
    """Verify conditional docs toggle accurately based on citizen slots."""
    graph = DocumentGraph()
    dwp = packs["TN-DWP"]

    slots_missing_death_cert = {
        "has_husband_death_certificate": False,
        "is_proxy_caller": True,
        "existing_application_status": "rejected",
        "has_valid_income_certificate": True,
        "income_cert_age_days": 90,
    }
    plan = graph.build_plan(dwp, slots_missing_death_cert, available_packs=packs)
    doc_ids = {doc.doc_id for doc in plan.required_documents}
    skipped_ids = {doc.doc_id for doc in plan.skipped_documents}

    assert "DOC-VAO-DEATH-ENQUIRY" in doc_ids
    assert "DOC-HUSBAND-DEATH-CERT" in skipped_ids
    assert "DOC-PROXY-AUTH" in doc_ids
    assert "DOC-PREV-APP-STATUS" in doc_ids


def test_rejection_warnings_and_expiry_detection(packs: dict[str, ServicePack]) -> None:
    """S14: detect Aadhaar-bank mismatch, missing NPCI DBT seeding, and expired income cert."""
    graph = DocumentGraph()
    dwp = packs["TN-DWP"]

    slots = {
        "has_valid_income_certificate": True,
        "income_cert_age_days": 400,
        "aadhaar_bank_name_match": False,
        "npci_dbt_seeded": False,
    }
    plan = graph.build_plan(dwp, slots, available_packs=packs)
    warning_ids = {w.warning_id for w in plan.warnings}

    assert "AADHAAR_BANK_NAME_MISMATCH" in warning_ids
    assert "NPCI_DBT_SEEDING" in warning_ids
    assert "EXPIRED_INCOME_CERT" in warning_ids
    assert "DOC-INCOME-CERT" in plan.expired_document_ids
    # Expired income certificate triggers prerequisite Step 1 -> TN-INC
    assert plan.prerequisite_pack_ids == ["TN-INC"]


def test_prerequisite_chaining_step1_to_step2_with_shared_slots(
    packs: dict[str, ServicePack],
) -> None:
    """S13: missing Income Certificate sequences Step 1 (TN-INC) -> Step 2 (TN-DWP) and carries slots."""
    graph = DocumentGraph()
    dwp = packs["TN-DWP"]

    slots = {
        "applicant_name": "Meenakshi",
        "applicant_age": 48,
        "marital_status": "widow",
        "residency_state": "Tamil Nadu",
        "district": "Thanjavur",
        "annual_household_income": {"value": 4500, "unit": "monthly"},
        "receives_other_pension": False,
        "remarried": False,
        "has_valid_income_certificate": False,
    }
    plan = graph.build_plan(dwp, slots, available_packs=packs)

    assert plan.prerequisite_pack_ids == ["TN-INC"]
    assert len(plan.steps) == 2

    step1, step2 = plan.steps
    assert step1.step_number == 1
    assert step1.pack_id == "TN-INC"
    assert step1.depends_on_pack_id is None
    assert step1.carried_slots["district"] == "Thanjavur"
    assert step1.carried_slots["applicant_age"] == 48
    assert step1.carried_slots["annual_household_income"] == 54000.0
    assert "taluk" in step1.missing_slots
    assert "has_ration_card_or_residence_proof" in step1.missing_slots

    assert step2.step_number == 2
    assert step2.pack_id == "TN-DWP"
    assert step2.depends_on_pack_id == "TN-INC"


def test_no_prerequisite_when_income_cert_valid_and_unexpired(
    packs: dict[str, ServicePack],
) -> None:
    """Valid, non-expired income certificate skips TN-INC and produces a single TN-DWP step."""
    graph = DocumentGraph()
    dwp = packs["TN-DWP"]

    slots = {
        "applicant_age": 45,
        "marital_status": "widow",
        "residency_state": "Tamil Nadu",
        "district": "Chennai",
        "annual_household_income": 48000,
        "receives_other_pension": False,
        "remarried": False,
        "has_valid_income_certificate": True,
        "income_cert_age_days": 120,
    }
    plan = graph.build_plan(dwp, slots, available_packs=packs)

    assert plan.prerequisite_pack_ids == []
    assert plan.expired_document_ids == []
    assert len(plan.steps) == 1
    assert plan.steps[0].pack_id == "TN-DWP"
