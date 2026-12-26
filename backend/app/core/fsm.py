"""Deterministic Finite State Machine (FSM) for Loop 1 citizen runtime (RQ-01..RQ-09)."""

from dataclasses import dataclass, field
from typing import Any

from app.core import replies, support_talk
from app.core.doc_graph import DocumentGraph, DocumentPlan
from app.core.policy_guard import GuardResult
from app.core.rule_engine import EligibilityVerdict, RuleEngine, RuleEvaluationResult
from app.core.safety_lexicon import safety_reply
from app.core.support_cues import starts_a_case
from app.core.support_guide import SupportGuide, get_guide
from app.models.service_pack import ServicePack, SlotDefinition
from app.models.session import (
    AuditEvent,
    CitizenSession,
    FSMState,
    SlotStatus,
    SlotValue,
    SupportCase,
)
from app.services.mock_form import generate_mock_form


@dataclass(slots=True)
class ExtractedTurnData:
    """Normalized NLU output consumed by the deterministic FSM."""

    intent: str = "unknown"
    pack_id: str | None = None
    candidate_pack_ids: list[str] = field(default_factory=list)
    confidence: float = 0.0
    caller_role: str = "applicant"
    proxy_mode: bool = False
    proxy_relationship: str | None = None
    extracted_slots: dict[str, Any] = field(default_factory=dict)
    is_correction: bool = False
    is_confirmation: bool = False
    is_denial: bool = False
    out_of_scope: bool = False
    out_of_scope_topic: str | None = None
    safety_concern: str = "none"


@dataclass(slots=True)
class FSMTurnResult:
    """Structured deterministic output emitted by `ConversationFSM.process_turn`."""

    state: FSMState
    response_intent: str
    prompt_spec: dict[str, Any]
    citations: list[str] = field(default_factory=list)
    rule_trace: list[dict[str, Any]] = field(default_factory=list)
    eligibility_verdict: str | None = None
    doc_plan: dict[str, Any] | None = None
    mock_form: dict[str, Any] | None = None
    audio_chunks_plan: list[list[str]] = field(default_factory=list)
    demand_job_query: str | None = None
    support_case: dict[str, Any] | None = None


class ConversationFSM:
    """Controls deterministic state transitions, slot checks, and pivots for Loop 1."""

    ASR_LOW_CONFIDENCE_THRESHOLD = 0.85
    ASR_GARBLED_THRESHOLD = 0.55
    INTENT_DISAMBIGUATE_THRESHOLD = 0.75

    def __init__(
        self,
        rule_engine: RuleEngine | None = None,
        doc_graph: DocumentGraph | None = None,
        support_guide: SupportGuide | None = None,
    ) -> None:
        self.rule_engine = rule_engine or RuleEngine()
        self.doc_graph = doc_graph or DocumentGraph(self.rule_engine)
        self.support_guide = support_guide or get_guide()

    def _support_case_turn(
        self,
        session: CitizenSession,
        utterance: str,
        ext: ExtractedTurnData,
        guard_result: GuardResult,
    ) -> FSMTurnResult:
        if session.support_case is None or session.support_case.done:
            session.support_case = SupportCase()
        turn = support_talk.take_turn(
            session.support_case,
            utterance,
            ext.extracted_slots,
            self.support_guide,
            language=session.language,
            agrees=ext.is_confirmation,
            disagrees=ext.is_denial,
        )
        self._record_transition(
            session, turn.state, turn.reason, redacted_fields=guard_result.redacted_fields
        )
        return FSMTurnResult(
            state=session.state,
            response_intent=turn.intent,
            prompt_spec={"fallback_text": turn.text},
            support_case=turn.result,
        )

    def _answer_after_case(
        self, session: CitizenSession, case: SupportCase, utterance: str
    ) -> FSMTurnResult:
        turn = support_talk.answer_after(case, utterance, self.support_guide, session.language)
        self._record_transition(session, turn.state, turn.reason)
        return FSMTurnResult(
            state=session.state,
            response_intent=turn.intent,
            prompt_spec={"fallback_text": turn.text},
            support_case=turn.result,
        )

    def missing_mandatory_slots(
        self, session: CitizenSession, pack: ServicePack
    ) -> list[str]:
        """Return mandatory slots that have not yet been provided or marked unknown."""
        missing: list[str] = []
        for slot_name in pack.required_slots:
            slot = session.slots.get(slot_name)
            if slot is None or slot.status == SlotStatus.MISSING:
                missing.append(slot_name)
        return missing

    def _record_transition(
        self,
        session: CitizenSession,
        to_state: FSMState,
        reason: str,
        *,
        citations: list[str] | None = None,
        redacted_fields: list[str] | None = None,
    ) -> None:
        from_state = session.state
        session.state = to_state
        session.audit_trail.append(
            AuditEvent(
                turn_index=session.turn_count,
                from_state=from_state,
                to_state=to_state,
                reason=reason,
                citations=citations or [],
                redacted_fields=redacted_fields or [],
            )
        )

    @staticmethod
    def _localized_question(slot_def: SlotDefinition, language: str) -> str:
        templates = slot_def.question_templates
        return getattr(templates, language, templates.en)

    def _apply_extracted_slots(
        self,
        session: CitizenSession,
        pack: ServicePack | None,
        raw_slots: dict[str, Any],
        *,
        asr_confidence: float,
        force_confirm: bool = False,
    ) -> bool:
        """Merge extracted or updated slots into `session.slots`; returns True if any changed."""
        changed = False
        for name, raw in raw_slots.items():
            slot_def = pack.get_slot(name) if pack is not None else None
            is_high_stakes = slot_def.high_stakes if slot_def is not None else False

            unknown = False
            unit: str | None = None
            val = raw
            if isinstance(raw, dict):
                unknown = bool(raw.get("unknown_by_user", False))
                unit = raw.get("unit")
                val = raw.get("value")

            if unknown:
                session.slots[name] = SlotValue(
                    name=name,
                    value=None,
                    status=SlotStatus.UNKNOWN_BY_USER,
                    confidence=asr_confidence,
                    source_turn=session.turn_count,
                    high_stakes=is_high_stakes,
                )
                changed = True
                continue

            if val is None:
                continue

            if slot_def is not None and slot_def.unit_normalization is not None and isinstance(val, (int, float)):
                val = slot_def.unit_normalization.normalize(val, unit)
                unit = slot_def.unit_normalization.canonical_unit

            status = (
                SlotStatus.CONFIRMED
                if (force_confirm or (asr_confidence >= self.ASR_LOW_CONFIDENCE_THRESHOLD and not is_high_stakes))
                else SlotStatus.CANDIDATE
            )
            session.slots[name] = SlotValue(
                name=name,
                value=val,
                unit=unit,
                status=status,
                confidence=asr_confidence,
                source_turn=session.turn_count,
                high_stakes=is_high_stakes,
            )
            changed = True
        return changed

    @staticmethod
    def _serialize_doc_plan(plan: DocumentPlan) -> dict[str, Any]:
        return {
            "required_documents": [
                {
                    "doc_id": d.doc_id,
                    "title": d.name_en,
                    "local_title": d.name_ta,
                    "name_en": d.name_en,
                    "name_ta": d.name_ta,
                    "name_hi": d.name_hi,
                    "required": d.mandatory,
                    "notes": d.notes_en,
                    "citation_id": d.citation_id,
                    "prerequisite_pack_id": d.prerequisite_pack_id,
                }
                for d in plan.required_documents
            ],
            "expired_document_ids": list(plan.expired_document_ids),
            "prerequisite_pack_ids": list(plan.prerequisite_pack_ids),
            "steps": [
                {
                    "step_number": s.step_number,
                    "pack_id": s.pack_id,
                    "pack_name_en": s.pack_name_en,
                    "title": s.title,
                    "reason": s.reason,
                    "depends_on_pack_id": s.depends_on_pack_id,
                    "carried_slots": s.carried_slots,
                    "missing_slots": s.missing_slots,
                }
                for s in plan.steps
            ],
            "warnings": [
                {
                    "warning_id": w.warning_id,
                    "severity": w.severity,
                    "message_en": w.message_en,
                    "remediation_en": w.remediation_en,
                }
                for w in plan.warnings
            ],
        }

    @staticmethod
    def _serialize_eval(result: RuleEvaluationResult) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        trace_dicts = [
            {
                "rule_id": entry.rule_id,
                "rule_kind": entry.rule_kind,
                "description": entry.description,
                "slot": entry.slot,
                "operator": entry.operator,
                "expected_value": entry.expected_value,
                "actual_value": entry.actual_value,
                "outcome": entry.outcome,
                "citation_id": entry.citation_id,
            }
            for entry in result.trace
        ]
        summary = {
            "verdict": result.verdict.value,
            "passed_rules": result.passed_rules,
            "failed_rules": result.failed_rules,
            "unknown_rules": result.unknown_rules,
            "citations": result.citations,
            "failed_citations": result.failed_citations,
        }
        return summary, trace_dicts

    def _run_evaluation_and_docs(
        self,
        session: CitizenSession,
        pack: ServicePack,
        available_packs: dict[str, ServicePack],
        *,
        reason_prefix: str,
    ) -> FSMTurnResult:
        """Run deterministic RuleEngine + DocumentGraph + MockForm/Prerequisite transition."""
        eval_res = self.rule_engine.evaluate_pack(pack, session.slots)
        eval_summary, trace_dicts = self._serialize_eval(eval_res)
        session.last_eligibility = eval_summary
        service = replies.service_name(pack.pack_id, session.language, pack.name_en)

        self._record_transition(
            session,
            FSMState.ELIGIBILITY_EVAL,
            f"{reason_prefix}: evaluated {pack.pack_id} -> {eval_res.verdict.value}",
            citations=eval_res.citations,
        )

        if eval_res.verdict == EligibilityVerdict.INELIGIBLE:
            referral_payload = {
                "pack_id": pack.pack_id,
                "verdict": EligibilityVerdict.INELIGIBLE.value,
                "failed_rules": eval_res.failed_rules,
                "failed_citations": eval_res.failed_citations,
                "referrals": pack.referrals.model_dump(),
            }
            session.last_mock_form = None
            self._record_transition(
                session,
                FSMState.MOCK_FORM_OR_REFERRAL,
                "Ineligible verdict -> official referral with cited grounds",
                citations=eval_res.failed_citations or eval_res.citations,
            )
            return FSMTurnResult(
                state=session.state,
                response_intent="ineligible_referral",
                prompt_spec={
                    "pack_id": pack.pack_id,
                    "scheme_name": pack.name_en,
                    "verdict": EligibilityVerdict.INELIGIBLE.value,
                    "failed_rules": trace_dicts,
                    "referrals": pack.referrals.model_dump(),
                    "fallback_text": replies.reply(
                        "not_a_match",
                        session.language,
                        service=service,
                        reasons=replies.reasons(eval_res.failed_rules, session.language),
                    ),
                },
                citations=eval_res.citations,
                rule_trace=trace_dicts,
                eligibility_verdict=eval_res.verdict.value,
                mock_form=referral_payload,
            )

        plan = self.doc_graph.build_plan(pack, session.slots, available_packs=available_packs)
        serialized_plan = self._serialize_doc_plan(plan)
        session.last_doc_plan = serialized_plan

        self._record_transition(
            session,
            FSMState.DOC_CHECK,
            f"Document checklist filtered ({len(plan.required_documents)} docs, {len(plan.warnings)} warnings)",
            citations=eval_res.citations,
        )

        # Low-literacy audio chunking (max 2 doc items per chunk, RQ-10)
        doc_names = [d.name_en for d in plan.required_documents]
        chunks = [doc_names[i : i + 2] for i in range(0, len(doc_names), 2)] if session.low_literacy_mode else []

        # Prerequisite pivot (RQ-05 / S13)
        if plan.prerequisite_pack_ids:
            prereq_id = plan.prerequisite_pack_ids[0]
            session.target_pack_id = pack.pack_id
            self._record_transition(
                session,
                FSMState.PREREQUISITE_PLAN,
                f"Missing/expired prerequisite {prereq_id} required before {pack.pack_id}",
                citations=eval_res.citations,
            )
            return FSMTurnResult(
                state=session.state,
                response_intent="prerequisite_plan",
                prompt_spec={
                    "pack_id": pack.pack_id,
                    "prerequisite_pack_id": prereq_id,
                    "verdict": eval_res.verdict.value,
                    "steps": serialized_plan["steps"],
                    "warnings": serialized_plan["warnings"],
                    "fallback_text": replies.reply(
                        "certificate_first", session.language, service=service
                    ),
                },
                citations=eval_res.citations,
                rule_trace=trace_dicts,
                eligibility_verdict=eval_res.verdict.value,
                doc_plan=serialized_plan,
                audio_chunks_plan=chunks,
            )

        mock_form = generate_mock_form(
            session, pack, eligibility=eval_res, doc_plan=plan
        )
        session.last_mock_form = mock_form
        self._record_transition(
            session,
            FSMState.MOCK_FORM_OR_REFERRAL,
            f"Generated watermarked mock draft form & e-Sevai handoff for {pack.pack_id}",
            citations=eval_res.citations,
        )
        return FSMTurnResult(
            state=session.state,
            response_intent="mock_form_and_checklist",
            prompt_spec={
                "pack_id": pack.pack_id,
                "scheme_name": pack.name_en,
                "verdict": eval_res.verdict.value,
                "watermark": mock_form["watermark"],
                "required_documents": serialized_plan["required_documents"],
                "warnings": serialized_plan["warnings"],
                "audio_chunks_plan": chunks,
                "referrals": pack.referrals.model_dump(),
                "fallback_text": replies.reply(
                    "ready"
                    if eval_res.verdict == EligibilityVerdict.ELIGIBLE
                    else "ready_not_sure",
                    session.language,
                    service=service,
                    papers=replies.paper_names(
                        serialized_plan["required_documents"], session.language
                    ),
                ),
            },
            citations=eval_res.citations,
            rule_trace=trace_dicts,
            eligibility_verdict=eval_res.verdict.value,
            doc_plan=serialized_plan,
            mock_form=mock_form,
            audio_chunks_plan=chunks,
        )

    def process_turn(
        self,
        session: CitizenSession,
        utterance: str,
        *,
        extraction: ExtractedTurnData | None = None,
        asr_confidence: float = 1.0,
        available_packs: dict[str, ServicePack],
        guard_result: GuardResult,
        event_type: str = "text_input",
        update_slots: dict[str, Any] | None = None,
    ) -> FSMTurnResult:
        """Advance the deterministic FSM by one citizen turn."""
        session.turn_count += 1
        ext = extraction or ExtractedTurnData()

        # 1. Safety / Emergency / Adversarial Policy Guard check (highest priority)
        if guard_result.escalate:
            target_state = (
                FSMState.EMERGENCY_ESCALATE
                if guard_result.escalation_type in ("emergency", "self_harm")
                else FSMState.ESCALATE
            )
            session.escalation_info = {
                "type": guard_result.escalation_type,
                "reason": guard_result.escalation_reason,
                "helplines": guard_result.helplines,
            }
            self._record_transition(
                session,
                target_state,
                guard_result.escalation_reason or "Policy escalation triggered",
                redacted_fields=guard_result.redacted_fields,
            )
            return FSMTurnResult(
                state=session.state,
                response_intent=f"escalate_{guard_result.escalation_type}",
                prompt_spec={
                    "escalation_type": guard_result.escalation_type,
                    "helplines": guard_result.helplines,
                    "reason": guard_result.escalation_reason,
                    "fallback_text": safety_reply(
                        guard_result.escalation_type, session.language
                    ),
                },
            )

        # 2. Proxy caller metadata tracking (RQ-01 / S02)
        if ext.proxy_mode or ext.caller_role == "caller":
            session.caller_role = "caller"
            session.proxy_mode = True
            if ext.proxy_relationship:
                session.proxy_relationship = ext.proxy_relationship
            session.slots["is_proxy_caller"] = SlotValue(
                name="is_proxy_caller",
                value=True,
                status=SlotStatus.CONFIRMED,
                confidence=1.0,
                source_turn=session.turn_count,
            )

        # 3. Consecutive ASR garbled input fallback (RQ-20). A support case judges the words
        # instead, because a clear one-word answer such as "Chennai" gets a low score.
        about_support = session.active_pack_id is None and (
            session.support_case is not None or starts_a_case(utterance)
        )
        if event_type == "audio_chunk" and not about_support and (
            asr_confidence < self.ASR_GARBLED_THRESHOLD or not utterance.strip()
        ):
            session.retry_count += 1
            if session.retry_count >= 2:
                if session.state not in (FSMState.MULTIMODAL_FALLBACK, FSMState.TRUST_SIDEBAR):
                    session.resume_state = session.state
                self._record_transition(
                    session,
                    FSMState.MULTIMODAL_FALLBACK,
                    f"Consecutive garbled ASR failures (retry_count={session.retry_count})",
                    redacted_fields=guard_result.redacted_fields,
                )
                return FSMTurnResult(
                    state=session.state,
                    response_intent="multimodal_fallback",
                    prompt_spec={
                        "retry_count": session.retry_count,
                        "fallback_text": replies.reply("please_type", session.language),
                    },
                )
            return FSMTurnResult(
                state=session.state,
                response_intent="asr_retry_once",
                prompt_spec={
                    "retry_count": session.retry_count,
                    "fallback_text": replies.reply("say_again", session.language),
                },
            )

        # Clear ASR retry counter on clear voice or text input
        session.retry_count = 0
        if session.state == FSMState.MULTIMODAL_FALLBACK:
            restored = session.resume_state or FSMState.INTAKE
            session.resume_state = None
            self._record_transition(
                session,
                restored,
                "Recovered from MULTIMODAL_FALLBACK via clear input",
            )

        # 4. Trust Sidebar & seamless resumption (S12)
        if ext.intent == "trust_question" or event_type == "trust_query":
            if session.state != FSMState.TRUST_SIDEBAR:
                session.resume_state = session.state
            self._record_transition(
                session,
                FSMState.TRUST_SIDEBAR,
                "Citizen asked trust/privacy/authority question",
                redacted_fields=guard_result.redacted_fields,
            )
            return FSMTurnResult(
                state=session.state,
                response_intent="trust_sidebar",
                prompt_spec={
                    "resume_state": session.resume_state.value if session.resume_state else "INTAKE",
                    "fallback_text": replies.reply("trust", session.language),
                },
            )

        if session.state == FSMState.TRUST_SIDEBAR:
            restored = session.resume_state or FSMState.INTAKE
            session.resume_state = None
            self._record_transition(
                session,
                restored,
                "Resumed from TRUST_SIDEBAR without losing slot state",
            )

        # 5. Support the caller already gets has stopped or did not arrive
        in_case = session.support_case is not None and not session.support_case.done
        new_case = session.active_pack_id is None and (
            event_type == "status_photo"
            or ext.intent == "support_stopped"
            or starts_a_case(utterance)
        )
        if session.support_case is not None and session.support_case.handed_over and not new_case:
            support_talk.reopen(session.support_case)
            in_case = True
        if event_type != "update_slot" and (in_case or new_case):
            return self._support_case_turn(session, utterance, ext, guard_result)
        if (
            session.support_case is not None
            and session.active_pack_id is None
            and event_type != "update_slot"
            and (support_talk.asks_about_result(utterance) or not (ext.pack_id or ext.out_of_scope))
        ):
            return self._answer_after_case(session, session.support_case, utterance)

        # 6. Mid-journey UPDATE_SLOT correction & immediate re-evaluation (RQ-06 / S10)
        if event_type == "update_slot" and update_slots:
            active_pack = (
                available_packs.get(session.active_pack_id) if session.active_pack_id else None
            )
            self._apply_extracted_slots(
                session,
                active_pack,
                update_slots,
                asr_confidence=1.0,
                force_confirm=True,
            )
            if active_pack is not None and not self.missing_mandatory_slots(session, active_pack):
                return self._run_evaluation_and_docs(
                    session,
                    active_pack,
                    available_packs,
                    reason_prefix="UPDATE_SLOT immediate recomputation",
                )

        active_pack = (
            available_packs.get(session.active_pack_id) if session.active_pack_id else None
        )

        # 7. Handle PREREQUISITE_PLAN pivot into Step 1 pack (e.g., TN-INC)
        if session.state == FSMState.PREREQUISITE_PLAN and session.last_doc_plan:
            prereq_ids = session.last_doc_plan.get("prerequisite_pack_ids", [])
            if prereq_ids and (ext.is_confirmation or ext.intent == "confirm" or not ext.is_denial):
                prereq_id = prereq_ids[0]
                prereq_pack = available_packs.get(prereq_id)
                if prereq_pack is not None:
                    session.active_pack_id = prereq_pack.pack_id
                    missing_prereq = self.missing_mandatory_slots(session, prereq_pack)
                    if missing_prereq:
                        self._record_transition(
                            session,
                            FSMState.SLOT_FILL,
                            f"Pivoted to prerequisite pack {prereq_id} carrying shared slots",
                        )
                        next_slot = prereq_pack.get_slot(missing_prereq[0])
                        q = (
                            self._localized_question(next_slot, session.language)
                            if next_slot
                            else f"Please provide {missing_prereq[0]}."
                        )
                        return FSMTurnResult(
                            state=session.state,
                            response_intent="ask_slot",
                            prompt_spec={
                                "pack_id": prereq_pack.pack_id,
                                "slot": missing_prereq[0],
                                "fallback_text": q,
                            },
                        )
                    return self._run_evaluation_and_docs(
                        session,
                        prereq_pack,
                        available_packs,
                        reason_prefix="Prerequisite pack evaluation",
                    )

        # 8. Handle mid-journey corrections during CONFIRM / post-evaluation states
        if ext.is_correction and ext.extracted_slots and active_pack is not None:
            self._apply_extracted_slots(
                session,
                active_pack,
                ext.extracted_slots,
                asr_confidence=asr_confidence,
                force_confirm=asr_confidence >= self.ASR_LOW_CONFIDENCE_THRESHOLD,
            )
            if session.state in (
                FSMState.CONFIRM,
                FSMState.ELIGIBILITY_EVAL,
                FSMState.DOC_CHECK,
                FSMState.MOCK_FORM_OR_REFERRAL,
                FSMState.COMPLETE,
            ) and not self.missing_mandatory_slots(session, active_pack):
                return self._run_evaluation_and_docs(
                    session,
                    active_pack,
                    available_packs,
                    reason_prefix="Mid-journey correction recomputation",
                )

        # 9. State-specific progression
        if session.state in (FSMState.INTAKE, FSMState.DISAMBIGUATE) or active_pack is None:
            if ext.out_of_scope:
                self._record_transition(
                    session,
                    FSMState.MOCK_FORM_OR_REFERRAL,
                    f"Out-of-scope scheme requested ({ext.out_of_scope_topic or utterance}) -> referral + Loop 2 queue",
                )
                return FSMTurnResult(
                    state=session.state,
                    response_intent="out_of_scope_referral",
                    demand_job_query=utterance,
                    prompt_spec={
                        "topic": ext.out_of_scope_topic or utterance,
                        "portal_url": "https://www.tnesevai.tn.gov.in/",
                        "helpline": "1100",
                        "fallback_text": replies.reply("out_of_scope", session.language),
                    },
                )

            if ext.pack_id in available_packs and (
                ext.confidence >= self.INTENT_DISAMBIGUATE_THRESHOLD
                or session.state == FSMState.DISAMBIGUATE
            ):
                active_pack = available_packs[ext.pack_id]
                session.active_pack_id = active_pack.pack_id
                session.candidate_pack_ids = []
                if ext.extracted_slots:
                    self._apply_extracted_slots(
                        session, active_pack, ext.extracted_slots, asr_confidence=asr_confidence
                    )
            else:
                candidates = [
                    pid for pid in ext.candidate_pack_ids if pid in available_packs
                ] or list(available_packs.keys())
                session.candidate_pack_ids = candidates
                self._record_transition(
                    session,
                    FSMState.DISAMBIGUATE,
                    f"Low intent confidence ({ext.confidence:.2f}) or vague opener -> disambiguate",
                )
                return FSMTurnResult(
                    state=session.state,
                    response_intent="disambiguate_scheme",
                    prompt_spec={
                        "candidates": candidates,
                        "fallback_text": replies.reply("which_service", session.language),
                    },
                )

        assert active_pack is not None
        if ext.extracted_slots and session.state == FSMState.SLOT_FILL:
            self._apply_extracted_slots(
                session, active_pack, ext.extracted_slots, asr_confidence=asr_confidence
            )

        # Confirm step handling
        if session.state == FSMState.CONFIRM:
            if ext.is_confirmation or event_type == "confirm":
                for slot in session.slots.values():
                    if slot.status == SlotStatus.CANDIDATE:
                        slot.status = SlotStatus.CONFIRMED
                return self._run_evaluation_and_docs(
                    session,
                    active_pack,
                    available_packs,
                    reason_prefix="Citizen confirmed high-stakes summary",
                )
            if ext.extracted_slots:
                self._apply_extracted_slots(
                    session,
                    active_pack,
                    ext.extracted_slots,
                    asr_confidence=asr_confidence,
                    force_confirm=True,
                )
                return self._run_evaluation_and_docs(
                    session,
                    active_pack,
                    available_packs,
                    reason_prefix="Updated and confirmed slots",
                )

        if session.state == FSMState.MOCK_FORM_OR_REFERRAL and (
            ext.is_confirmation or event_type == "confirm"
        ):
            self._record_transition(
                session,
                FSMState.COMPLETE,
                "Citizen acknowledged draft mock form / referral",
            )
            return FSMTurnResult(
                state=session.state,
                response_intent="complete",
                prompt_spec={
                    "pack_id": active_pack.pack_id,
                    "fallback_text": replies.reply("done", session.language),
                },
                mock_form=session.last_mock_form,
                doc_plan=session.last_doc_plan,
            )

        # Check remaining mandatory slots (also catch CANDIDATE high-stakes/low-ASR slots)
        missing = self.missing_mandatory_slots(session, active_pack)
        if missing:
            if session.state != FSMState.SLOT_FILL:
                self._record_transition(
                    session,
                    FSMState.SLOT_FILL,
                    f"Collecting {len(missing)} mandatory slot(s) for {active_pack.pack_id}",
                )
            next_slot_name = missing[0]
            slot_def = active_pack.get_slot(next_slot_name)
            question = (
                self._localized_question(slot_def, session.language)
                if slot_def is not None
                else f"Please provide {next_slot_name}."
            )
            return FSMTurnResult(
                state=session.state,
                response_intent="ask_slot",
                prompt_spec={
                    "pack_id": active_pack.pack_id,
                    "slot": next_slot_name,
                    "proxy_mode": session.proxy_mode,
                    "fallback_text": question,
                },
            )

        # All mandatory slots filled or unknown_by_user -> read-back CONFIRM (RQ-06)
        high_stakes_summary = {
            slot.name: slot.value
            for slot in session.slots.values()
            if (slot.high_stakes or slot.status == SlotStatus.CANDIDATE) and slot.value is not None
        }
        self._record_transition(
            session,
            FSMState.CONFIRM,
            f"All mandatory slots collected for {active_pack.pack_id}; awaiting high-stakes confirmation",
        )
        told_us = {
            name: session.slots[name].value
            for name in active_pack.required_slots
            if name in session.slots and session.slots[name].value is not None
        }
        return FSMTurnResult(
            state=session.state,
            response_intent="confirm_high_stakes",
            prompt_spec={
                "pack_id": active_pack.pack_id,
                "summary": high_stakes_summary,
                "fallback_text": replies.application_summary(told_us, session.language),
            },
        )
