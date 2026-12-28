"""Call states, the support case, and the saved session with its audit trail."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class FSMState(StrEnum):
    """Where a call is. Only `ConversationFSM` moves it."""

    INTAKE = "INTAKE"
    DISAMBIGUATE = "DISAMBIGUATE"
    SLOT_FILL = "SLOT_FILL"
    CONFIRM = "CONFIRM"
    REFERRAL = "REFERRAL"
    TRUST_SIDEBAR = "TRUST_SIDEBAR"
    MULTIMODAL_FALLBACK = "MULTIMODAL_FALLBACK"
    ESCALATE = "ESCALATE"
    EMERGENCY_ESCALATE = "EMERGENCY_ESCALATE"
    COMPLETE = "COMPLETE"


class AuditEvent(BaseModel):
    """Immutable audit record of a state change or guard action."""

    model_config = ConfigDict(extra="forbid")

    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    turn_index: int
    from_state: FSMState
    to_state: FSMState
    reason: str
    redacted_fields: list[str] = Field(default_factory=list)


class SupportCase(BaseModel):
    """What we know so far about support that stopped, and what we are waiting for."""

    model_config = ConfigDict(extra="forbid")

    scheme: str | None = None
    scheme_name: str | None = None  # The caller's own name for a scheme outside our list.
    pension_kind: str | None = None
    person: str = "self"
    state: str | None = None
    district: str | None = None
    last_paid: str | None = None
    record_number: str | None = None
    record: dict[str, Any] | None = None
    told: str | None = None
    told_by: Literal["caller", "page", "photo"] = "caller"
    no_screen: bool = False  # A keypad phone, so the caller cannot open a page or send a photo.
    answers: dict[str, str] = Field(default_factory=dict)
    skipped: list[str] = Field(default_factory=list)
    news: list[dict[str, Any]] = Field(default_factory=list)
    waiting_for: str | None = None
    turns: int = 0
    unclear_turns: int = 0
    confirmed: bool = False
    done: bool = False
    handed_over: bool = False


class CitizenSession(BaseModel):
    """One caller's session. It is saved after every turn, so a dropped call can carry on."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    language: str = "tanglish"
    caller_role: Literal["applicant", "caller"] = "applicant"
    proxy_mode: bool = False
    proxy_relationship: str | None = None
    low_literacy_mode: bool = False
    state: FSMState = FSMState.INTAKE
    resume_state: FSMState | None = None
    retry_count: int = 0
    escalation_info: dict[str, Any] | None = None
    support_case: SupportCase | None = None
    audit_trail: list[AuditEvent] = Field(default_factory=list)
    turn_count: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
