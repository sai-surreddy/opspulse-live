"""Multimodal Gemini Vision Root-Cause Analysis for uploaded/pasted error screenshots."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, Tuple

from app.agents import GeminiCommanderBridge


def _clean_b64(raw: str) -> str:
    if "," in raw and raw.startswith("data:"):
        return raw.split(",", 1)[1].strip()
    return raw.strip()


async def analyze_error_screenshot(
    bridge: GeminiCommanderBridge,
    image_base64: str,
    mime_type: str,
    user_prompt: str,
) -> Tuple[Dict[str, Any], bool]:
    """Call Gemini Multimodal Vision to extract incident details from a screenshot."""
    clean_data = _clean_b64(image_base64)
    fallback = {
        "service": "payment-webhook-worker",
        "severity": "P1",
        "error_rate_pct": 18.4,
        "p99_latency_ms": 3120,
        "revenue_at_risk_inr_per_min": 32000,
        "suspected_commit": "rel-v3.12.4 (HTTP 502 upstream timeout spike)",
        "recommended_action": "Rollback payment-webhook-worker to rel-v3.12.3 and flush dead-letter queue.",
        "spoken_summary": (
            "Gemini Vision detected an HTTP 502 timeout spike at 18.4 percent on payment-webhook-worker "
            "from release v3.12.4, risking 32000 rupees per minute."
        ),
    }
    has_cloud_iam = bool(bridge.gcp_project and os.getenv("K_SERVICE"))
    if (not bridge.api_key and not has_cloud_iam) or os.getenv("OPSPULSE_OFFLINE") == "1" or not clean_data:
        return fallback, False

    system_prompt = (
        "You are OpsPulse Live Multimodal Triage Agent. Inspect the provided error screenshot/chart/log "
        "and return strict JSON with keys: service (string), severity ('P1'|'P2'), error_rate_pct (number), "
        "p99_latency_ms (integer), revenue_at_risk_inr_per_min (integer), suspected_commit (string), "
        "recommended_action (string), spoken_summary (concise 1-2 sentence voice summary of what the screenshot shows)."
    )
    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": user_prompt or "Diagnose this operational screenshot."},
                    {"inlineData": {"mimeType": mime_type or "image/png", "data": clean_data}},
                ],
            }
        ],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
    }
    parsed, used_gemini = await bridge.post_gemini_json(body)
    if used_gemini and isinstance(parsed, dict) and "service" in parsed:
        return {
            "service": str(parsed.get("service", fallback["service"])),
            "severity": "P1" if str(parsed.get("severity", "P1")).upper() == "P1" else "P2",
            "error_rate_pct": float(parsed.get("error_rate_pct", fallback["error_rate_pct"])),
            "p99_latency_ms": int(parsed.get("p99_latency_ms", fallback["p99_latency_ms"])),
            "revenue_at_risk_inr_per_min": int(
                parsed.get("revenue_at_risk_inr_per_min", fallback["revenue_at_risk_inr_per_min"])
            ),
            "suspected_commit": str(parsed.get("suspected_commit", fallback["suspected_commit"])),
            "recommended_action": str(parsed.get("recommended_action", fallback["recommended_action"])),
            "spoken_summary": str(parsed.get("spoken_summary", fallback["spoken_summary"])),
        }, True

    return fallback, False
