"""Read-only pages behind the Inspector: times, costs, one session's records and the facts we hold."""

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.api.ws_citizen import get_runtime

router = APIRouter()


@router.get("/guide")
async def get_guide_summary(request: Request) -> dict[str, Any]:
    """Count the schemes, reasons, proof questions and sources that answers come from."""
    guide = get_runtime(request).fsm.support_guide
    return {
        "schemes": sum(name != "other" for name in guide.schemes),
        "reasons": len(guide.causes),
        "questions": len(guide.checks),
        "sources": len(guide.sources),
        "checked_on": guide.checked_on,
    }


@router.get("/queue")
async def get_demand_queue(request: Request) -> dict[str, Any]:
    """List what callers asked for that the app cannot answer yet."""
    return get_runtime(request).demand_queue.read()


@router.get("/telemetry")
async def get_telemetry_summary(request: Request) -> dict[str, Any]:
    """Return total and middle times, and the cost in rupees and dollars."""
    return get_runtime(request).telemetry.get_summary()


@router.get("/sessions/{session_id}/audit")
async def export_session_audit(session_id: str, request: Request) -> dict[str, Any]:
    """Return one session's state changes and turn records, without private numbers."""
    bundle = get_runtime(request).telemetry.export_session_audit(session_id)
    if bundle is None:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    return bundle


@router.post("/cache/prewarm")
async def prewarm_tts_cache(request: Request) -> dict[str, int]:
    """Make the opening and safety sentences in advance, so they play at once."""
    static_prompts = [
        ("Vanakkam! Enna government scheme help venum?", "tanglish"),
        ("Namaste! Aapko kis sarkari yojana ki jaankari chahiye?", "hinglish"),
        ("This is an unofficial preparation assistant — we never ask for OTPs or full Aadhaar.", "en"),
    ]
    warmed = await get_runtime(request).speech_gateway.prewarm_static_prompts(static_prompts)
    return {"warmed": warmed}
