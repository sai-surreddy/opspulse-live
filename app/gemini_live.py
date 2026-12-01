"""Real-time Gemini Live API (BidiGenerateContent) WebSocket bridge with ADK tool execution."""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any, Dict

from fastapi import WebSocket, WebSocketDisconnect

from app.agents import OpsPulseOrchestrator
from app.models import ApprovalDecisionRequest


def build_gemini_live_setup(model: str) -> Dict[str, Any]:
    """Construct BidiGenerateContent setup payload with OpsPulse Live tools."""
    return {
        "setup": {
            "model": f"models/{model}",
            "generationConfig": {
                "responseModalities": ["AUDIO", "TEXT"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {"voiceName": "Aoede"}
                    }
                },
            },
            "systemInstruction": {
                "parts": [
                    {
                        "text": (
                            "You are OpsPulse Live Commander Agent. Help enterprise on-call leads "
                            "in English or Hinglish/Hindi. Always use tools to investigate BigQuery "
                            "incidents and NEVER claim a production rollback succeeded unless the "
                            "Policy Guardrail Voice HITL confirmation has been verified."
                        )
                    }
                ]
            },
            "tools": [
                {
                    "functionDeclarations": [
                        {
                            "name": "run_opspulse_workflow",
                            "description": (
                                "Delegate an enterprise ops command (triage, rollback_and_notify, "
                                "create_ticket, status_summary) through the ADK A2A mesh & Policy Guardrail."
                            ),
                            "parameters": {
                                "type": "OBJECT",
                                "properties": {
                                    "transcript": {"type": "STRING"},
                                    "operator": {"type": "STRING"},
                                },
                                "required": ["transcript"],
                            },
                        },
                        {
                            "name": "verify_voice_approval",
                            "description": "Verify spoken HITL approval or rejection for a pending HIGH-risk action.",
                            "parameters": {
                                "type": "OBJECT",
                                "properties": {
                                    "approval_id": {"type": "STRING"},
                                    "decision": {"type": "STRING", "enum": ["approve", "reject"]},
                                    "spoken_confirmation": {"type": "STRING"},
                                },
                                "required": ["approval_id", "decision"],
                            },
                        },
                    ]
                }
            ],
        }
    }


async def relay_gemini_live_session(
    client_ws: WebSocket, orchestrator: OpsPulseOrchestrator
) -> None:
    """Bridge browser WebSocket <-> Gemini Live API, falling back gracefully if offline."""
    await client_ws.accept()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_LIVE_MODEL", "gemini-2.0-flash-live-001")

    if not api_key or os.getenv("OPSPULSE_OFFLINE") == "1":
        await client_ws.send_json(
            {
                "type": "live_status",
                "mode": "adk_sandbox",
                "message": "GEMINI_API_KEY not active; using local ADK A2A WebSocket mode.",
            }
        )
        await client_ws.close()
        return

    import websockets  # type: ignore

    upstream_url = (
        "wss://generativelanguage.googleapis.com/ws/"
        "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
        f"?key={api_key}"
    )

    try:
        async with websockets.connect(upstream_url, max_size=8 * 1024 * 1024) as gemini_ws:
            await gemini_ws.send(json.dumps(build_gemini_live_setup(model)))
            await client_ws.send_json({"type": "live_status", "mode": "gemini_live", "model": model})

            async def browser_to_gemini() -> None:
                while True:
                    payload = await client_ws.receive_text()
                    await gemini_ws.send(payload)

            async def gemini_to_browser() -> None:
                async for raw_msg in gemini_ws:
                    data = json.loads(raw_msg)
                    tool_call = data.get("toolCall")
                    if tool_call:
                        responses = []
                        for call in tool_call.get("functionCalls", []):
                            name = call.get("name")
                            args = call.get("args", {})
                            if name == "run_opspulse_workflow":
                                wf = await orchestrator.handle_voice_command(
                                    args.get("transcript", ""),
                                    operator=args.get("operator", "oncall-lead@enterprise.in"),
                                )
                                res_dict = wf.model_dump()
                                await client_ws.send_json({"type": "workflow_result", "data": res_dict})
                                responses.append({"id": call["id"], "name": name, "response": res_dict})
                            elif name == "verify_voice_approval":
                                wf = orchestrator.handle_approval(
                                    ApprovalDecisionRequest(
                                        approval_id=args.get("approval_id", ""),
                                        decision=args.get("decision", "approve"),
                                        spoken_confirmation=args.get("spoken_confirmation"),
                                    )
                                )
                                res_dict = wf.model_dump()
                                await client_ws.send_json({"type": "workflow_result", "data": res_dict})
                                responses.append({"id": call["id"], "name": name, "response": res_dict})
                        if responses:
                            await gemini_ws.send(
                                json.dumps({"toolResponse": {"functionResponses": responses}})
                            )
                    else:
                        await client_ws.send_json({"type": "gemini_live_event", "data": data})

            await asyncio.gather(browser_to_gemini(), gemini_to_browser())
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        try:
            await client_ws.send_json({"type": "live_error", "detail": str(exc)})
        except Exception:
            pass
