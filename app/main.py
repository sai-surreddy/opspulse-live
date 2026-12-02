"""FastAPI server for OpsPulse Live — Voice-Driven Enterprise Workflow Console."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.agents import OpsPulseOrchestrator
from app.cloud_connectors import build_a2a_agent_card, connector_status
from app.enterprise_store import EnterpriseSandboxStore
from app.gemini_live import relay_gemini_live_session
from app.models import ApprovalDecisionRequest, BargeInRequest, VoiceCommandRequest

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
