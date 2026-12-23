"""Unit tests for deterministic RuleEngine evaluation, boundary math, and unit normalization."""

import json
from pathlib import Path

import pytest

from app.core.rule_engine import EligibilityVerdict, RuleEngine
from app.models.service_pack import ServicePack
from app.models.session import SlotStatus, SlotValue

LIVE_DIR = Path(__file__).resolve().parents[2] / "backend" / "service_packs" / "live"


@pytest.fixture
def tn_dwp_pack() -> ServicePack:
    data = json.loads((LIVE_DIR / "tn_dwp.json").read_text(encoding="utf-8"))
    return ServicePack.model_validate(data)


def _base_eligible_slots() -> dict:
    return {
        "applicant_age": 42,
        "marital_status": "widow",
        "residency_state": "Tamil Nadu",
        "district": "Madurai",
        "annual_household_income": 72000,
        "receives_other_pension": False,
        "remarried": False,
        "has_valid_income_certificate": True,
    }


def test_income_boundary_72000_eligible_vs_73000_ineligible(tn_dwp_pack: ServicePack) -> None:
    """S03 exact boundary math: INR 72,000 is eligible; 72,001 and 73,000 are ineligible."""
    engine = RuleEngine()

    res_72k = engine.evaluate_pack(tn_dwp_pack, _base_eligible_slots())
    assert res_72k.verdict == EligibilityVerdict.ELIGIBLE
    assert "TN-DWP-INCOME-CAP" in res_72k.passed_rules
    assert "TN-SWD-DWP-03" in res_72k.citations

    slots_72001 = _base_eligible_slots()
    slots_72001["annual_household_income"] = 72001
    res_72001 = engine.evaluate_pack(tn_dwp_pack, slots_72001)
    assert res_72001.verdict == EligibilityVerdict.INELIGIBLE
    assert "TN-DWP-INCOME-CAP" in res_72001.failed_rules
    assert res_72001.failed_citations == ["TN-SWD-DWP-03"]

    slots_73k = _base_eligible_slots()
    slots_73k["annual_household_income"] = 73000
    res_73k = engine.evaluate_pack(tn_dwp_pack, slots_73k)
    assert res_73k.verdict == EligibilityVerdict.INELIGIBLE
    assert "TN-DWP-INCOME-CAP" in res_73k.failed_rules


def test_age_boundary_18_vs_17(tn_dwp_pack: ServicePack) -> None:
    """Age 18 passes statutory minimum; age 17 is ineligible with citation."""
    engine = RuleEngine()

    slots_18 = _base_eligible_slots()
    slots_18["applicant_age"] = 18
    assert engine.evaluate_pack(tn_dwp_pack, slots_18).verdict == EligibilityVerdict.ELIGIBLE

    slots_17 = _base_eligible_slots()
    slots_17["applicant_age"] = 17
    res_17 = engine.evaluate_pack(tn_dwp_pack, slots_17)
    assert res_17.verdict == EligibilityVerdict.INELIGIBLE
    assert "TN-DWP-AGE-MIN" in res_17.failed_rules
    assert "TN-SWD-DWP-01" in res_17.failed_citations


def test_monthly_to_annual_income_normalization(tn_dwp_pack: ServicePack) -> None:
    """S10 unit normalization: 6,000/month -> 72,000/year (ELIGIBLE); 6,100/month -> 73,200 (INELIGIBLE)."""
    engine = RuleEngine()

    monthly_6000 = _base_eligible_slots()
    monthly_6000["annual_household_income"] = {"value": 6000, "unit": "monthly"}
    res_ok = engine.evaluate_pack(tn_dwp_pack, monthly_6000)
    assert res_ok.verdict == EligibilityVerdict.ELIGIBLE
    assert res_ok.normalized_slots["annual_household_income"] == 72000.0

    monthly_6100 = _base_eligible_slots()
    monthly_6100["annual_household_income"] = {"value": 6100, "unit": "per_month"}
    res_fail = engine.evaluate_pack(tn_dwp_pack, monthly_6100)
    assert res_fail.verdict == EligibilityVerdict.INELIGIBLE
    assert res_fail.normalized_slots["annual_household_income"] == 73200.0
    assert "TN-DWP-INCOME-CAP" in res_fail.failed_rules

    bad_unit = _base_eligible_slots()
    bad_unit["annual_household_income"] = {"value": 500, "unit": "weekly"}
    with pytest.raises(ValueError, match="Unsupported unit"):
        engine.evaluate_pack(tn_dwp_pack, bad_unit)


def test_exclusion_rules_override_inclusion(tn_dwp_pack: ServicePack) -> None:
    """Receiving another pension or remarrying triggers INELIGIBLE with exact citation."""
    engine = RuleEngine()

    other_pension = _base_eligible_slots()
    other_pension["receives_other_pension"] = True
    res_pension = engine.evaluate_pack(tn_dwp_pack, other_pension)
    assert res_pension.verdict == EligibilityVerdict.INELIGIBLE
    assert "TN-DWP-EXCL-OTHER-PENSION" in res_pension.failed_rules
    assert "TN-SWD-DWP-04" in res_pension.failed_citations

    remarried = _base_eligible_slots()
    remarried["remarried"] = True
    res_remarried = engine.evaluate_pack(tn_dwp_pack, remarried)
    assert res_remarried.verdict == EligibilityVerdict.INELIGIBLE
    assert "TN-DWP-EXCL-REMARRIED" in res_remarried.failed_rules


def test_provisional_verdict_when_slot_unknown_by_user(tn_dwp_pack: ServicePack) -> None:
    """S11 unknown_by_user yields PROVISIONAL unless a known exclusion already disqualifies."""
    engine = RuleEngine()

    slots = _base_eligible_slots()
    slots["annual_household_income"] = SlotValue(
        name="annual_household_income",
        value=None,
        status=SlotStatus.UNKNOWN_BY_USER,
    )
    res_prov = engine.evaluate_pack(tn_dwp_pack, slots)
    assert res_prov.verdict == EligibilityVerdict.PROVISIONAL
    assert "TN-DWP-INCOME-CAP" in res_prov.unknown_rules

    # Even if income is unknown, an explicit exclusion must still produce INELIGIBLE.
    slots["receives_other_pension"] = True
    res_excl = engine.evaluate_pack(tn_dwp_pack, slots)
    assert res_excl.verdict == EligibilityVerdict.INELIGIBLE


def test_fixed_assets_cap_optional_and_enforced(tn_dwp_pack: ServicePack) -> None:
    """Fixed assets <= 1,00,000 passes (or when omitted); > 1,00,000 yields INELIGIBLE."""
    engine = RuleEngine()

    at_cap = _base_eligible_slots()
    at_cap["fixed_assets_inr"] = 100000
    assert engine.evaluate_pack(tn_dwp_pack, at_cap).verdict == EligibilityVerdict.ELIGIBLE

    over_cap = _base_eligible_slots()
    over_cap["fixed_assets_inr"] = 100001
    res_fail = engine.evaluate_pack(tn_dwp_pack, over_cap)
    assert res_fail.verdict == EligibilityVerdict.INELIGIBLE
    assert "TN-DWP-FIXED-ASSETS-CAP" in res_fail.failed_rules
    assert "TN-SWD-DWP-01" in res_fail.failed_citations
