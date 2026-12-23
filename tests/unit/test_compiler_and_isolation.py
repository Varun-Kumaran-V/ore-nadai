"""Unit & integration tests for Loop 2 compiler pipeline and strict STAGING isolation."""

import json
import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.ws_citizen import Loop1Runtime
from app.compiler.ingest_agent import IngestAgent
from app.compiler.qa_verifier import QAVerifier
from app.compiler.registry import ServicePackRegistry
from app.core.telemetry import TelemetryLedger
from app.main import create_app
from app.models.service_pack import PackStatus, ServicePack
from app.services.llm_router import LLMRouter
from app.services.speech_gateway import SpeechGateway


def test_real_staging_packs_validate_and_are_isolated_from_loop1() -> None:
    """IN-PMK and IN-OAP must exist in staging/ with QA=10/10 and NEVER load in Loop 1 live."""
    registry = ServicePackRegistry()
    live_ids = {p.pack_id for p in registry.list_live_packs()}
    staging_entries = {e["pack"].pack_id: e for e in registry.list_staging_entries()}

    assert "TN-DWP" in live_ids
    assert "TN-INC" in live_ids
    assert "IN-PMK" in staging_entries
    assert "IN-OAP" in staging_entries

    # Strict Loop 1 isolation: staged packs MUST NOT appear in live packs
    assert "IN-PMK" not in live_ids
    assert "IN-OAP" not in live_ids

    for pid in ("IN-PMK", "IN-OAP"):
        entry = staging_entries[pid]
        assert entry["pack"].status == PackStatus.STAGING
        qa = entry["qa_report"]
        assert qa is not None
        assert qa["passed"] is True
        assert qa["citation_alignment_score"] >= QAVerifier.MIN_CITATION_ALIGNMENT
        assert len(qa["synthetic_tests"]) == 10
        assert all(t["passed"] for t in qa["synthetic_tests"])


def test_registry_ignores_staging_status_even_if_misplaced_in_live(tmp_path: Path) -> None:
    """Even if a STAGING JSON were placed in live/, list_live_packs() must reject it."""
    reg = ServicePackRegistry(base_dir=tmp_path)
    reg.live_dir.mkdir(parents=True)
    staged_src = (
        Path(__file__).resolve().parents[2]
        / "backend"
        / "service_packs"
        / "staging"
        / "in_pmk.json"
    )
    shutil.copy(staged_src, reg.live_dir / "in_pmk.json")
    assert reg.list_live_packs() == []


def test_ingest_agent_html_extraction_and_hash(tmp_path: Path) -> None:
    """IngestAgent extracts section anchors from HTML and detects content drift via SHA-256."""
    html_file = tmp_path / "scheme.html"
    html_file.write_text(
        "<html><head><title>Test Scheme</title><script>bad()</script></head>"
        "<body><h1>Eligibility</h1><p>Age 60 years and BPL.</p>"
        "<h2>Documents</h2><p>Aadhaar card required.</p></body></html>",
        encoding="utf-8",
    )
    ingest = IngestAgent()
    assert ingest.is_official_url("https://pmkisan.gov.in/") is True
    assert ingest.is_official_url("https://random-blog.example.com/") is False

    doc1 = ingest.ingest_text(
        source_url="https://pmkisan.gov.in/",
        title="PM-KISAN",
        raw_text="# Eligibility\nAge 18 years",
    )
    doc2 = ingest.ingest_text(
        source_url="https://pmkisan.gov.in/",
        title="PM-KISAN",
        raw_text="# Eligibility\nAge 21 years",
    )
    assert doc1.content_hash != doc2.content_hash

    import asyncio

    html_doc = asyncio.run(ingest.fetch_source(str(html_file)))
    assert "bad()" not in html_doc.raw_text
    assert len(html_doc.sections) >= 2
    assert html_doc.sections[0].anchor_id


def test_loop2_rest_compile_staging_isolation_and_approve(tmp_path: Path) -> None:
    """End-to-end Loop 2: demand queue -> compile -> staging (blocked) -> approve -> LIVE."""
    packs_dir = tmp_path / "service_packs"
    (packs_dir / "live").mkdir(parents=True)
    (packs_dir / "staging").mkdir(parents=True)
    (packs_dir / "queue.json").write_text(
        json.dumps({"schema_version": "1.0", "jobs": []}), encoding="utf-8"
    )

    reg = ServicePackRegistry(base_dir=packs_dir)
    runtime = Loop1Runtime(
        registry=reg,
        speech_gateway=SpeechGateway(cache_dir=tmp_path / "tts", mock_mode=True),
        llm_router=LLMRouter(api_key=""),
        telemetry=TelemetryLedger(db_path=tmp_path / "telemetry.db"),
    )
    app = create_app(runtime=runtime)

    pmk_text = (
        "# Eligibility Criteria\n"
        "Landholding farmer families in India with cultivable land > 0 hectares receive Rs. 6,000/year.\n"
        "# Exclusion Categories\n"
        "Institutional landholders, income tax payers, and pensioners >= Rs. 10,000/month are excluded.\n"
        "# Required Documents\n"
        "Aadhaar Card with e-KYC, Patta/Khatauni land record, and NPCI DBT seeded bank passbook."
    )

    with TestClient(app) as client:
        # 1. Citizen asks for uncompiled PM-KISAN in Loop 1 -> queued, NOT served
        with client.websocket_connect("/ws/citizen/loop1-oos") as ws:
            ws.receive_json()  # session_restored
            ws.send_json(
                {
                    "event_type": "text_input",
                    "session_id": "loop1-oos",
                    "payload": {"text": "I want to apply for PM Kisan farmer scheme"},
                }
            )
            resp = ws.receive_json()
            assert resp["event_type"] == "assistant_response"
            assert resp["payload"]["response_intent"] == "out_of_scope_referral"
            ws.receive_json()  # inspector_debug
            ws.close()

        q_resp = client.get("/admin/compiler/queue")
        assert q_resp.status_code == 200
        jobs = q_resp.json()["jobs"]
        assert len(jobs) == 1
        assert jobs[0]["status"] == "QUEUED"
        job_id = jobs[0]["job_id"]

        # 2. Compile into STAGING via Loop 2 REST API
        comp_resp = client.post(
            "/admin/compiler/compile",
            json={
                "pack_id": "IN-PMK",
                "service_name": "PM-KISAN",
                "source_url": "https://pmkisan.gov.in/",
                "raw_text": pmk_text,
                "job_id": job_id,
            },
        )
        assert comp_resp.status_code == 200
        comp_data = comp_resp.json()
        assert comp_data["status"] == "STAGING"
        assert comp_data["qa_report"]["passed"] is True
        assert len(comp_data["qa_report"]["synthetic_tests"]) == 10

        # 3. Inspect STAGING queue
        stg_resp = client.get("/admin/compiler/staging")
        assert stg_resp.status_code == 200
        assert stg_resp.json()["count"] == 1
        assert stg_resp.json()["packs"][0]["pack_id"] == "IN-PMK"

        # 4. Loop 1 STILL blocks STAGING pack
        assert client.get("/api/admin/packs/IN-PMK").status_code == 404

        # 5. Human one-click approval promotes STAGING -> LIVE
        appr_resp = client.post("/admin/compiler/approve/IN-PMK")
        assert appr_resp.status_code == 200
        assert appr_resp.json()["status"] == "LIVE"

        # 6. Now Loop 1 serves IN-PMK & queue job updated to LIVE
        live_resp = client.get("/api/admin/packs/IN-PMK")
        assert live_resp.status_code == 200
        assert ServicePack.model_validate(live_resp.json()).status == PackStatus.LIVE
        assert client.get("/admin/compiler/queue").json()["jobs"][0]["status"] == "LIVE"

        # 7. QA gate rejects ungrounded source text (missing numeric thresholds)
        bad_resp = client.post(
            "/admin/compiler/compile",
            json={
                "pack_id": "IN-PMK",
                "service_name": "PM-KISAN",
                "source_url": "https://pmkisan.gov.in/",
                "raw_text": "Unrelated empty text without numbers or criteria.",
            },
        )
        assert bad_resp.status_code == 422
