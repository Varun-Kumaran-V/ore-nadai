"""Moves a call from state to state. The support case itself runs in `support_talk.py`."""

from dataclasses import dataclass, field
from typing import Any

from app.core import replies, support_talk
from app.core.policy_guard import GuardResult
from app.core.safety_lexicon import safety_reply
from app.core.support_cues import names_support, starts_a_case
from app.core.support_guide import SupportGuide, get_guide
from app.models.session import AuditEvent, CitizenSession, FSMState, SupportCase


@dataclass(slots=True)
class ExtractedTurnData:
    """What the language model, or the phrase lists, picked out of one turn."""

    intent: str = "unknown"
    caller_role: str = "applicant"
    proxy_mode: bool = False
    proxy_relationship: str | None = None
    extracted_slots: dict[str, Any] = field(default_factory=dict)
    is_confirmation: bool = False
    is_denial: bool = False
    out_of_scope: bool = False
    out_of_scope_topic: str | None = None
    safety_concern: str = "none"


@dataclass(slots=True)
class FSMTurnResult:
    """The next state and the reply for one turn."""

    state: FSMState
    response_intent: str
    prompt_spec: dict[str, Any]
    demand_job_query: str | None = None
    support_case: dict[str, Any] | None = None


class ConversationFSM:
    """Decides the next state of a call with fixed rules."""

    ASR_GARBLED_THRESHOLD = 0.55

    def __init__(self, support_guide: SupportGuide | None = None) -> None:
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

    def _record_transition(
        self,
        session: CitizenSession,
        to_state: FSMState,
        reason: str,
        *,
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
                redacted_fields=redacted_fields or [],
            )
        )

    def process_turn(
        self,
        session: CitizenSession,
        utterance: str,
        *,
        extraction: ExtractedTurnData | None = None,
        asr_confidence: float = 1.0,
        guard_result: GuardResult,
        event_type: str = "text_input",
    ) -> FSMTurnResult:
        """Move the call on by one turn."""
        session.turn_count += 1
        ext = extraction or ExtractedTurnData()

        # 1. Danger, legal trouble and attempts to trick the app come first.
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

        # 2. Remember when someone calls for another person.
        if ext.proxy_mode or ext.caller_role == "caller":
            session.caller_role = "caller"
            session.proxy_mode = True
            if ext.proxy_relationship:
                session.proxy_relationship = ext.proxy_relationship

        # 3. Speech we could not hear. A support case judges the words instead, because a clear
        # one-word answer such as "Chennai" gets a low score.
        about_support = session.support_case is not None or starts_a_case(utterance)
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
                    f"Could not hear the caller {session.retry_count} times in a row",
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

        session.retry_count = 0
        if session.state == FSMState.MULTIMODAL_FALLBACK:
            restored = session.resume_state or FSMState.INTAKE
            session.resume_state = None
            self._record_transition(session, restored, "Heard the caller again")

        # 4. "Are you the government?" gets an answer, and the call then carries on where it was.
        if ext.intent == "trust_question":
            if session.state != FSMState.TRUST_SIDEBAR:
                session.resume_state = session.state
            self._record_transition(
                session,
                FSMState.TRUST_SIDEBAR,
                "Caller asked who we are or what happens to their details",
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
            self._record_transition(session, restored, "Carried on after the trust question")

        # 5. Support the caller already gets has stopped or did not arrive.
        case = session.support_case
        in_case = case is not None and not case.done
        new_case = (
            event_type == "status_photo"
            or ext.intent == "support_stopped"
            or starts_a_case(utterance)
            # We just asked what stopped, so the name of a scheme is the answer.
            or (session.state == FSMState.DISAMBIGUATE and names_support(utterance))
        )
        if case is not None and case.handed_over and not new_case:
            support_talk.reopen(case)
            in_case = True
        if in_case or new_case:
            return self._support_case_turn(session, utterance, ext, guard_result)
        if case is not None and (
            support_talk.asks_about_result(utterance) or not ext.out_of_scope
        ):
            return self._answer_after_case(session, case, utterance)

        # 6. Something we have no checked facts for, such as applying for a new scheme.
        if ext.out_of_scope:
            topic = ext.out_of_scope_topic or utterance
            self._record_transition(
                session, FSMState.REFERRAL, f"Outside what we can answer ({topic})"
            )
            return FSMTurnResult(
                state=session.state,
                response_intent="out_of_scope_referral",
                demand_job_query=utterance,
                prompt_spec={
                    "topic": topic,
                    "fallback_text": replies.reply("out_of_scope", session.language),
                },
            )

        # 7. Not clear yet, so ask what stopped.
        self._record_transition(session, FSMState.DISAMBIGUATE, "Asked which support stopped")
        return FSMTurnResult(
            state=session.state,
            response_intent="ask_what_stopped",
            prompt_spec={"fallback_text": replies.reply("which_service", session.language)},
        )
