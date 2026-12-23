"""Unit tests for ConversationFSM transitions, pivots, fallbacks, and self-correction."""

from app.compiler.registry import ServicePackRegistry
from app.core.fsm import ConversationFSM, ExtractedTurnData
from app.core.policy_guard import PolicyGuard
from app.models.session import CitizenSession, FSMState, SlotStatus, SlotValue


def _packs() -> dict:
    return ServicePackRegistry().get_live_pack_map()


def test_proxy_caller_and_disambiguation_flow() -> None:
    """S02/S09: low confidence triggers DISAMBIGUATE; proxy caller metadata persists."""
    fsm = ConversationFSM()
    guard = PolicyGuard()
    packs = _packs()
    session = CitizenSession(session_id="fsm-proxy")

    # Vague opener -> DISAMBIGUATE
    res1 = fsm.process_turn(
        session,
        "Need help for my mother",
        extraction=ExtractedTurnData(
            intent="vague_need",
            candidate_pack_ids=["TN-DWP", "TN-INC"],
            confidence=0.45,
            caller_role="caller",
            proxy_mode=True,
            proxy_relationship="mother",
        ),
        available_packs=packs,
        guard_result=guard.inspect_input("Need help for my mother"),
    )
    assert res1.state == FSMState.DISAMBIGUATE
    assert session.proxy_mode is True
    assert session.caller_role == "caller"
    assert session.slots["is_proxy_caller"].value is True

    # User selects TN-DWP -> SLOT_FILL
    res2 = fsm.process_turn(
        session,
        "Widow pension",
        extraction=ExtractedTurnData(intent="apply_scheme", pack_id="TN-DWP", confidence=0.9),
        available_packs=packs,
        guard_result=guard.inspect_input("Widow pension"),
    )
    assert res2.state == FSMState.SLOT_FILL
    assert session.active_pack_id == "TN-DWP"


def test_trust_sidebar_resumes_without_state_loss() -> None:
    """S12: TRUST_SIDEBAR interrupts mid-SLOT_FILL and restores exact state and slots."""
    fsm = ConversationFSM()
    guard = PolicyGuard()
    packs = _packs()
    session = CitizenSession(
        session_id="fsm-trust",
        state=FSMState.SLOT_FILL,
        active_pack_id="TN-DWP",
        slots={
            "applicant_age": SlotValue(name="applicant_age", value=50, status=SlotStatus.CONFIRMED),
            "district": SlotValue(name="district", value="Madurai", status=SlotStatus.CONFIRMED),
        },
    )

    res_trust = fsm.process_turn(
        session,
        "Is this official government or will you steal my Aadhaar?",
        extraction=ExtractedTurnData(intent="trust_question", confidence=0.95),
        available_packs=packs,
        guard_result=guard.inspect_input("Is this official government?"),
    )
    assert res_trust.state == FSMState.TRUST_SIDEBAR
    assert session.resume_state == FSMState.SLOT_FILL

    # Citizen continues -> resumes SLOT_FILL with prior slots intact
    res_resume = fsm.process_turn(
        session,
        "Okay, continue. Widow",
        extraction=ExtractedTurnData(
            intent="provide_info",
            extracted_slots={"marital_status": "widow"},
            confidence=0.9,
        ),
        available_packs=packs,
        guard_result=guard.inspect_input("Okay, continue. Widow"),
    )
    assert res_resume.state == FSMState.SLOT_FILL
    assert session.slots["applicant_age"].value == 50
    assert session.slots["district"].value == "Madurai"
    assert session.slots["marital_status"].value == "widow"


def test_update_slot_recomputes_eligibility_immediately() -> None:
    """S10: mid-journey UPDATE_SLOT flips ELIGIBLE -> INELIGIBLE when income exceeds 72k."""
    fsm = ConversationFSM()
    guard = PolicyGuard()
    packs = _packs()
    session = CitizenSession(
        session_id="fsm-update",
        state=FSMState.COMPLETE,
        active_pack_id="TN-DWP",
        slots={
            "applicant_age": SlotValue(name="applicant_age", value=45, status=SlotStatus.CONFIRMED, high_stakes=True),
            "marital_status": SlotValue(name="marital_status", value="widow", status=SlotStatus.CONFIRMED),
            "residency_state": SlotValue(name="residency_state", value="Tamil Nadu", status=SlotStatus.CONFIRMED),
            "district": SlotValue(name="district", value="Madurai", status=SlotStatus.CONFIRMED, high_stakes=True),
            "annual_household_income": SlotValue(
                name="annual_household_income", value=72000.0, unit="INR/year", status=SlotStatus.CONFIRMED, high_stakes=True
            ),
            "receives_other_pension": SlotValue(name="receives_other_pension", value=False, status=SlotStatus.CONFIRMED),
            "remarried": SlotValue(name="remarried", value=False, status=SlotStatus.CONFIRMED),
            "has_valid_income_certificate": SlotValue(name="has_valid_income_certificate", value=True, status=SlotStatus.CONFIRMED),
        },
    )

    res = fsm.process_turn(
        session,
        "UPDATE_SLOT",
        available_packs=packs,
        guard_result=guard.inspect_input("UPDATE_SLOT"),
        event_type="update_slot",
        update_slots={"annual_household_income": {"value": 7000, "unit": "monthly"}},
    )
    assert res.eligibility_verdict == "INELIGIBLE"
    assert res.state == FSMState.MOCK_FORM_OR_REFERRAL
    assert session.slots["annual_household_income"].value == 84000.0


def test_prerequisite_pivot_and_multimodal_fallback() -> None:
    """S13 + S20: missing income cert pivots TN-DWP -> TN-INC; 2 garbled ASR turns trigger fallback."""
    fsm = ConversationFSM()
    guard = PolicyGuard()
    packs = _packs()
    session = CitizenSession(
        session_id="fsm-prereq",
        state=FSMState.CONFIRM,
        active_pack_id="TN-DWP",
        slots={
            "applicant_age": SlotValue(name="applicant_age", value=45, status=SlotStatus.CANDIDATE, high_stakes=True),
            "marital_status": SlotValue(name="marital_status", value="widow", status=SlotStatus.CONFIRMED),
            "residency_state": SlotValue(name="residency_state", value="Tamil Nadu", status=SlotStatus.CONFIRMED),
            "district": SlotValue(name="district", value="Thanjavur", status=SlotStatus.CANDIDATE, high_stakes=True),
            "annual_household_income": SlotValue(
                name="annual_household_income", value=54000.0, unit="INR/year", status=SlotStatus.CANDIDATE, high_stakes=True
            ),
            "receives_other_pension": SlotValue(name="receives_other_pension", value=False, status=SlotStatus.CONFIRMED),
            "remarried": SlotValue(name="remarried", value=False, status=SlotStatus.CONFIRMED),
            "has_valid_income_certificate": SlotValue(name="has_valid_income_certificate", value=False, status=SlotStatus.CONFIRMED),
        },
    )

    # Confirm -> ELIGIBILITY_EVAL -> DOC_CHECK -> PREREQUISITE_PLAN
    res_confirm = fsm.process_turn(
        session,
        "Yes, correct",
        extraction=ExtractedTurnData(intent="confirm", is_confirmation=True),
        available_packs=packs,
        guard_result=guard.inspect_input("Yes, correct"),
    )
    assert res_confirm.state == FSMState.PREREQUISITE_PLAN
    assert res_confirm.doc_plan is not None
    assert res_confirm.doc_plan["prerequisite_pack_ids"] == ["TN-INC"]

    # Pivot into TN-INC -> asks for missing slot `taluk` while preserving district/income/age
    res_pivot = fsm.process_turn(
        session,
        "Yes, help me get the income certificate",
        extraction=ExtractedTurnData(intent="confirm", is_confirmation=True),
        available_packs=packs,
        guard_result=guard.inspect_input("Yes, help me get the income certificate"),
    )
    assert res_pivot.state == FSMState.SLOT_FILL
    assert session.active_pack_id == "TN-INC"
    assert res_pivot.prompt_spec["slot"] == "taluk"

    # Two consecutive garbled audio turns -> MULTIMODAL_FALLBACK
    res_asr1 = fsm.process_turn(
        session,
        "",
        asr_confidence=0.30,
        available_packs=packs,
        guard_result=guard.inspect_input(""),
        event_type="audio_chunk",
    )
    assert res_asr1.response_intent == "asr_retry_once"
    res_asr2 = fsm.process_turn(
        session,
        "...",
        asr_confidence=0.25,
        available_packs=packs,
        guard_result=guard.inspect_input("..."),
        event_type="audio_chunk",
    )
    assert res_asr2.state == FSMState.MULTIMODAL_FALLBACK


def test_out_of_scope_emits_demand_job(tmp_path) -> None:
    """S18: uncompiled scheme safely refers citizen and returns demand_job_query."""
    fsm = ConversationFSM()
    guard = PolicyGuard()
    packs = _packs()
    session = CitizenSession(session_id="fsm-oos")

    res = fsm.process_turn(
        session,
        "I want to apply for PM Awas housing scheme",
        extraction=ExtractedTurnData(
            intent="out_of_scope",
            out_of_scope=True,
            out_of_scope_topic="PM Awas housing scheme",
            confidence=0.9,
        ),
        available_packs=packs,
        guard_result=guard.inspect_input("I want to apply for PM Awas housing scheme"),
    )
    assert res.state == FSMState.MOCK_FORM_OR_REFERRAL
    assert res.demand_job_query is not None
