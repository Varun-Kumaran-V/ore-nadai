"""WebSocket event contracts between the web frontend and Loop 1 backend."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.session import FSMState


class WSEventType(StrEnum):
    """Supported WebSocket client<->server message types."""

    # Client -> Server
    AUDIO_CHUNK = "audio_chunk"
    TEXT_INPUT = "text_input"
    UPDATE_SLOT = "update_slot"
    STATUS_PHOTO = "status_photo"
    CANCEL_TTS = "cancel_tts"
    BARGE_IN = "barge_in"
    SET_PREFERENCES = "set_preferences"

    # Server -> Client
    SESSION_RESTORED = "session_restored"
    TRANSCRIPT = "transcript"
    ASSISTANT_RESPONSE = "assistant_response"
    AUDIO_OUT = "audio_out"
    TTS_CANCELLED = "tts_cancelled"
    INSPECTOR_DEBUG = "inspector_debug"
    ERROR = "error"


class ClientEvent(BaseModel):
    """Inbound event sent by the web frontend."""

    model_config = ConfigDict(extra="forbid")

    event_type: WSEventType
    session_id: str
    payload: dict[str, Any] = Field(default_factory=dict)


class ServerEvent(BaseModel):
    """Outbound event streamed from the backend to the frontend."""

    model_config = ConfigDict(extra="forbid")

    event_type: WSEventType
    session_id: str
    state: FSMState
    payload: dict[str, Any] = Field(default_factory=dict)


class InspectorEvent(BaseModel):
    """Judge Inspector observability event emitted per turn (RQ-09)."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    turn_index: int
    fsm_state: FSMState
    active_pack_id: str | None = None
    proxy_mode: bool = False
    caller_role: str = "applicant"
    slots: dict[str, Any] = Field(default_factory=dict)
    rule_trace: list[dict[str, Any]] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)
    latency_ms: dict[str, float] = Field(default_factory=dict)
    cost_inr: float = 0.0
    cost_usd: float = 0.0
    guard_events: list[str] = Field(default_factory=list)
