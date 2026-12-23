"""Judge Inspector, telemetry, audit export, and Loop 2 compiler REST endpoints."""

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.ws_citizen import get_runtime
from app.compiler.ingest_agent import IngestAgent
from app.compiler.qa_verifier import QAVerifier
from app.compiler.schema_compiler import SchemaCompilerAgent

router = APIRouter()


class CompileRequest(BaseModel):
    """Payload to trigger Loop 2 autonomous Service Pack compilation."""

    pack_id: str = Field(min_length=1)
    service_name: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    raw_text: str | None = None
    job_id: str | None = None


@router.get("/packs")
async def list_service_packs(request: Request) -> dict[str, Any]:
    """List LIVE packs, STAGING pack IDs, and queued citizen demand jobs."""
    runtime = get_runtime(request)
    live_packs = runtime.registry.list_live_packs()
    return {
        "live": [
            {
                "pack_id": p.pack_id,
                "version": p.version,
                "name_en": p.name_en,
                "name_ta": p.name_ta,
                "name_hi": p.name_hi,
                "jurisdiction": p.jurisdiction,
                "status": p.status.value,
                "hotword_count": len(p.hotwords),
            }
            for p in live_packs
        ],
        "staging": runtime.registry.list_staging_pack_ids(),
        "queue": runtime.registry.read_queue().get("jobs", []),
    }


@router.get("/packs/{pack_id}")
async def get_live_pack(pack_id: str, request: Request) -> dict[str, Any]:
    """Return full schema of a human-approved LIVE Service Pack (staging is blocked)."""
    runtime = get_runtime(request)
    packs = runtime.registry.get_live_pack_map()
    pack = packs.get(pack_id)
    if pack is None:
        raise HTTPException(
            status_code=404,
            detail=f"LIVE Service Pack '{pack_id}' not found (STAGING packs are blocked from Loop 1).",
        )
    return pack.model_dump(mode="json")


@router.get("/telemetry")
async def get_telemetry_summary(request: Request) -> dict[str, Any]:
    """Return aggregated latency (ms) and INR/USD cost metrics."""
    runtime = get_runtime(request)
    return runtime.telemetry.get_summary()


@router.get("/sessions/{session_id}/audit")
async def export_session_audit(session_id: str, request: Request) -> dict[str, Any]:
    """Export complete redacted JSON audit trail and turn telemetry for a session."""
    runtime = get_runtime(request)
    bundle = runtime.telemetry.export_session_audit(session_id)
    if bundle is None:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    return bundle


@router.post("/cache/prewarm")
async def prewarm_tts_cache(request: Request) -> dict[str, int]:
    """Pre-warm static welcome and safety disclaimer prompts in `backend/cache/tts/`."""
    runtime = get_runtime(request)
    static_prompts = [
        ("Vanakkam! Enna government scheme help venum?", "tanglish"),
        ("Namaste! Aapko kis sarkari yojana ki jaankari chahiye?", "hinglish"),
        ("This is an unofficial preparation assistant — we never ask for OTPs or full Aadhaar.", "en"),
    ]
    warmed = await runtime.speech_gateway.prewarm_static_prompts(static_prompts)
    return {"warmed": warmed}


@router.get("/compiler/queue")
async def get_compiler_queue(request: Request) -> dict[str, Any]:
    """Return Loop 2 demand-signal queue (`QUEUED -> COMPILING -> STAGING -> LIVE`)."""
    runtime = get_runtime(request)
    return runtime.registry.read_queue()


@router.post("/compiler/compile")
async def compile_service_pack(
    payload: CompileRequest, request: Request
) -> dict[str, Any]:
    """Run Ingest -> SchemaCompiler -> QAVerifier and stage pack if QA passes."""
    runtime = get_runtime(request)
    if payload.job_id:
        runtime.registry.update_job_status(
            payload.job_id, "COMPILING", pack_id=payload.pack_id
        )

    ingest = IngestAgent()
    compiler = SchemaCompilerAgent()
    verifier = QAVerifier()

    try:
        doc = await ingest.fetch_source(
            payload.source_url,
            title=payload.service_name,
            raw_text_override=payload.raw_text,
        )
        pack = await compiler.compile(
            doc, payload.pack_id, service_name=payload.service_name
        )
        qa_report = verifier.verify(pack, doc)
    except Exception as exc:
        if payload.job_id:
            runtime.registry.update_job_status(
                payload.job_id, "FAILED", pack_id=payload.pack_id, error=str(exc)
            )
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    qa_dict = qa_report.to_dict()
    if not qa_report.passed:
        if payload.job_id:
            runtime.registry.update_job_status(
                payload.job_id,
                "FAILED",
                pack_id=pack.pack_id,
                error="; ".join(qa_report.failures),
            )
        raise HTTPException(
            status_code=422,
            detail={"message": "QA verification gate failed", "qa_report": qa_dict},
        )

    staged_path = runtime.registry.save_to_staging(pack, qa_dict)
    if payload.job_id:
        runtime.registry.update_job_status(
            payload.job_id, "STAGING", pack_id=pack.pack_id
        )

    return {
        "status": "STAGING",
        "pack_id": pack.pack_id,
        "staged_file": staged_path.name,
        "qa_report": qa_dict,
    }


@router.get("/compiler/staging")
async def list_staging_packs(request: Request) -> dict[str, Any]:
    """Return all STAGING Service Packs along with citation proofs and QA reports."""
    runtime = get_runtime(request)
    entries = runtime.registry.list_staging_entries()
    return {
        "count": len(entries),
        "packs": [
            {
                "pack_id": entry["pack"].pack_id,
                "filename": entry["filename"],
                "service_pack": entry["pack"].model_dump(mode="json"),
                "qa_report": entry["qa_report"],
            }
            for entry in entries
        ],
    }


@router.post("/compiler/approve/{pack_id}")
async def approve_staging_pack(pack_id: str, request: Request) -> dict[str, Any]:
    """Promote a QA-verified Service Pack from STAGING to LIVE for Loop 1 serving."""
    runtime = get_runtime(request)
    try:
        live_pack = runtime.registry.promote_to_live(pack_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "status": live_pack.status.value,
        "pack_id": live_pack.pack_id,
        "message": f"Promoted '{live_pack.pack_id}' from STAGING to LIVE.",
    }
