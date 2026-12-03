"""FastAPI server for OpsPulse Live — Voice-Driven Enterprise Workflow Console."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Dict

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.agents import OpsPulseOrchestrator
from app.cloud_connectors import build_a2a_agent_card, connector_status, synthesize_cloud_tts
from app.enterprise_store import EnterpriseSandboxStore
from app.gemini_live import relay_gemini_live_session
from app.models import (
    ApprovalDecisionRequest,
    BargeInRequest,
    PolicyConfigUpdateRequest,
    ScreenshotAnalysisRequest,
    TtsRequest,
    VoiceCommandRequest,
)

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
DECK_DIR = BASE_DIR / "deck"

app = FastAPI(
    title="OpsPulse Live — Gemini Enterprise Voice Workflow Agent",
    version="1.0.0",
)

store = EnterpriseSandboxStore()
orchestrator = OpsPulseOrchestrator(store)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
if DECK_DIR.exists():
    app.mount("/deck", StaticFiles(directory=str(DECK_DIR)), name="deck")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/pitch")
async def pitch_deck() -> FileResponse:
    return FileResponse(DECK_DIR / "pitch-deck.html")


@app.get("/api/health")
async def health() -> Dict[str, str]:
    return {"status": "ok", "service": "OpsPulse Live"}


@app.get("/.well-known/agent.json")
async def a2a_agent_card(request: Request) -> JSONResponse:
    return JSONResponse(build_a2a_agent_card(str(request.base_url)))


@app.get("/api/a2a/agents")
async def a2a_agents(request: Request) -> JSONResponse:
    return JSONResponse(build_a2a_agent_card(str(request.base_url)))


@app.get("/api/connectors")
async def get_connectors() -> JSONResponse:
    status = connector_status()
    status["last_gemini_error"] = orchestrator.gemini.last_error
    return JSONResponse(status)


@app.websocket("/ws/gemini-live")
async def gemini_live_ws(websocket: WebSocket) -> None:
    await relay_gemini_live_session(websocket, orchestrator)


@app.get("/api/state")
async def get_state() -> JSONResponse:
    return JSONResponse(store.snapshot())


@app.post("/api/voice-command")
async def voice_command(req: VoiceCommandRequest) -> JSONResponse:
    result = await orchestrator.handle_voice_command(req.transcript, operator=req.operator)
    return JSONResponse(result.model_dump())


@app.post("/api/approve")
async def approve(req: ApprovalDecisionRequest) -> JSONResponse:
    result = orchestrator.handle_approval(req)
    return JSONResponse(result.model_dump())


@app.post("/api/barge-in")
async def barge_in(req: BargeInRequest) -> JSONResponse:
    result = await orchestrator.handle_barge_in(req.reason, req.new_transcript)
    return JSONResponse(result.model_dump())


@app.post("/api/reset")
async def reset_sandbox() -> JSONResponse:
    store.reset()
    return JSONResponse(store.snapshot())


@app.post("/api/policy-config")
async def update_policy_config(req: PolicyConfigUpdateRequest) -> JSONResponse:
    store.policy_config.hitl_revenue_threshold_inr_per_min = req.hitl_revenue_threshold_inr_per_min
    store.policy_config.auto_execute_medium_tickets = req.auto_execute_medium_tickets
    store.policy_config.daily_spend_cap_usd = req.daily_spend_cap_usd
    if req.custom_webhook_url is not None:
        store.custom_webhook_url = req.custom_webhook_url.strip()
    store.append_audit(
        actor="AgentDesignerUI",
        event_type="POLICY_CONFIG_UPDATED",
        summary=(
            f"Updated HITL revenue threshold to INR {req.hitl_revenue_threshold_inr_per_min}/min; "
            f"auto_medium={req.auto_execute_medium_tickets}."
        ),
        metadata=store.policy_config.model_dump(),
    )
    return JSONResponse(store.snapshot())


@app.post("/api/analyze-screenshot")
async def analyze_screenshot(req: ScreenshotAnalysisRequest) -> JSONResponse:
    result = await orchestrator.handle_screenshot_triage(
        req.image_base64, req.mime_type, req.prompt, operator=req.operator
    )
    return JSONResponse(result.model_dump())


@app.post("/api/tts")
async def text_to_speech(req: TtsRequest) -> JSONResponse:
    token = await orchestrator.gemini.fetch_access_token()
    audio_b64 = await synthesize_cloud_tts(req.text, req.language, token)
    return JSONResponse({"audio_base64": audio_b64, "provider": "google_cloud_neural2" if audio_b64 else "browser_fallback"})


@app.get("/demo-target/checkout")
async def demo_target_checkout() -> JSONResponse:
    """Live simulated microservice endpoint that returns real HTTP 500 under chaos and 200 after rollback."""
    target = store.target_service_state
    if target.get("chaos_active"):
        return JSONResponse(
            {
                "ok": False,
                "service": "upi-checkout-gateway",
                "version": target["version"],
                "error": "RedisConnectionPoolExhausted",
            },
            status_code=500,
        )
    return JSONResponse(
        {
            "ok": True,
            "service": "upi-checkout-gateway",
            "version": target["version"],
            "latency_ms": 38,
        },
        status_code=200,
    )


@app.post("/demo-target/chaos")
async def inject_target_chaos() -> JSONResponse:
    store.target_service_state.update(
        {
            "version": "rel-v4.19.2",
            "chaos_active": True,
            "last_http_status": 500,
            "last_latency_ms": 2840,
            "probes_failed": store.target_service_state.get("probes_failed", 0) + 1,
        }
    )
    store.deployments["upi-checkout-gateway"] = "rel-v4.19.2 (CHAOS)"
    inc = next((i for i in store.incidents if i["incident_id"] == "INC-2048"), None)
    if inc:
        inc["status"] = "OPEN"
        inc["error_rate_pct"] = 14.8
        inc["p99_latency_ms"] = 2840
    store.telemetry_series.append({"label": "Chaos", "error_pct": 16.2, "p99_ms": 2950})
    store.append_audit(
        actor="ChaosInjector",
        event_type="CHAOS_FAULT_INJECTED",
        summary="Injected Redis connection pool fault into live /demo-target/checkout (rel-v4.19.2, HTTP 500).",
    )
    return JSONResponse(store.snapshot())


@app.post("/demo-target/probe")
async def probe_target_service() -> JSONResponse:
    t0 = time.perf_counter()
    resp = await demo_target_checkout()
    elapsed_ms = max(12, int((time.perf_counter() - t0) * 1000))
    is_ok = resp.status_code == 200
    target = store.target_service_state
    target["last_http_status"] = resp.status_code
    target["last_latency_ms"] = elapsed_ms if is_ok else 2450
    if is_ok:
        target["probes_ok"] = target.get("probes_ok", 0) + 1
        store.telemetry_series.append({"label": "Probe", "error_pct": 0.4, "p99_ms": elapsed_ms})
    else:
        target["probes_failed"] = target.get("probes_failed", 0) + 1
        store.telemetry_series.append({"label": "Probe", "error_pct": 15.4, "p99_ms": 2450})
    return JSONResponse({"http_status": resp.status_code, "state_snapshot": store.snapshot()})


@app.websocket("/ws/live")
async def live_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "state", "data": store.snapshot()})
    try:
        while True:
            msg = await websocket.receive_json()
            kind = msg.get("type")
            if kind == "voice_command":
                res = await orchestrator.handle_voice_command(
                    msg.get("transcript", ""),
                    operator=msg.get("operator", "oncall-lead@enterprise.in"),
                )
                await websocket.send_json({"type": "workflow_result", "data": res.model_dump()})
            elif kind == "barge_in":
                res = await orchestrator.handle_barge_in(
                    msg.get("reason", "Voice barge-in"),
                    msg.get("new_transcript"),
                )
                await websocket.send_json({"type": "workflow_result", "data": res.model_dump()})
            elif kind == "approve":
                res = orchestrator.handle_approval(
                    ApprovalDecisionRequest(
                        approval_id=msg.get("approval_id", ""),
                        decision=msg.get("decision", "approve"),
                        spoken_confirmation=msg.get("spoken_confirmation"),
                    )
                )
                await websocket.send_json({"type": "workflow_result", "data": res.model_dump()})
    except WebSocketDisconnect:
        pass
