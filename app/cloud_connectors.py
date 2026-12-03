"""Optional Google Cloud & SaaS connectors (BigQuery, Cloud TTS, Firestore, Webhook, GitHub, A2A)."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

import httpx


def connector_status() -> Dict[str, Any]:
    """Return runtime status of live cloud and external connectors."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    auth_mode = "vertex_express" if api_key.startswith("AQ.") else ("ai_studio" if api_key else "none")
    return {
        "gemini_api_configured": bool(api_key),
        "gemini_auth_mode": auth_mode,
        "gemini_live_model": os.getenv("GEMINI_LIVE_MODEL", "gemini-2.0-flash-live-001"),
        "gcp_project_id": os.getenv("GCP_PROJECT_ID", "sandbox-local"),
        "bigquery_live": os.getenv("ENABLE_REAL_BIGQUERY") == "1",
        "firestore_live": os.getenv("ENABLE_FIRESTORE") == "1",
        "cloud_tts_ready": bool(os.getenv("K_SERVICE") and os.getenv("GCP_PROJECT_ID")),
        "slack_webhook_configured": bool(os.getenv("SLACK_WEBHOOK_URL", "").strip()),
        "github_issue_configured": bool(os.getenv("GITHUB_TOKEN", "").strip()),
        "offline_mode": os.getenv("OPSPULSE_OFFLINE") == "1",
    }


def post_slack_webhook(channel: str, text: str, webhook_override: Optional[str] = None) -> bool:
    """Send a real webhook notification (Slack/Discord/Webhook.site) when URL is configured."""
    webhook = (webhook_override or os.getenv("SLACK_WEBHOOK_URL", "")).strip()
    if not webhook or os.getenv("OPSPULSE_OFFLINE") == "1":
        return False
    payload: Dict[str, Any]
    if "discord.com/api/webhooks" in webhook:
        payload = {"content": f"**[{channel}]** {text}"}
    else:
        payload = {"text": f"[{channel}] {text}", "channel": channel, "source": "OpsPulse Live"}
    try:
        with httpx.Client(timeout=3.5) as client:
            resp = client.post(webhook, json=payload)
            return resp.status_code < 300
    except Exception:
        return False


def create_github_issue(title: str, body: str) -> Optional[str]:
    """Create a real GitHub Issue when GITHUB_TOKEN is set; returns HTML URL on success."""
    token = os.getenv("GITHUB_TOKEN", "").strip()
    repo = os.getenv("GITHUB_REPO", "sai-surreddy/opspulse-live").strip()
    if not token or not repo or os.getenv("OPSPULSE_OFFLINE") == "1":
        return None
    try:
        with httpx.Client(timeout=4.0) as client:
            resp = client.post(
                f"https://api.github.com/repos/{repo}/issues",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github+json",
                },
                json={"title": title, "body": body, "labels": ["opspulse-incident"]},
            )
            if resp.status_code < 300:
                return resp.json().get("html_url")
    except Exception:
        pass
    return None


def write_firestore_audit(entry: Dict[str, Any]) -> bool:
    """Persist audit ledger record to Google Cloud Firestore when ENABLE_FIRESTORE=1."""
    if os.getenv("ENABLE_FIRESTORE") != "1" or os.getenv("OPSPULSE_OFFLINE") == "1":
        return False
    try:
        from google.cloud import firestore  # type: ignore

        client = firestore.Client(project=os.getenv("GCP_PROJECT_ID") or None)
        client.collection("opspulse_audit_ledger").document(f"seq-{entry['seq']:06d}").set(entry)
        return True
    except Exception:
        return False


def query_bigquery_telemetry(sql: str, fallback_row: Dict[str, Any]) -> Dict[str, Any]:
    """Query Google Cloud BigQuery when ENABLE_REAL_BIGQUERY=1; otherwise return sandbox row."""
    if os.getenv("ENABLE_REAL_BIGQUERY") == "1" and os.getenv("OPSPULSE_OFFLINE") != "1":
        try:
            from google.cloud import bigquery  # type: ignore

            location = os.getenv("BQ_LOCATION", "asia-south1")
            client = bigquery.Client(project=os.getenv("GCP_PROJECT_ID") or None, location=location)
            rows = [dict(row.items()) for row in client.query(sql, location=location).result(timeout=8.0)]
            if rows:
                return {
                    "source": "Google Cloud BigQuery (LIVE)",
                    "rows": rows,
                }
        except Exception as exc:
            return {
                "source": f"BigQuery Sandbox Telemetry (fallback: {type(exc).__name__})",
                "rows": [fallback_row],
            }

    return {
        "source": "BigQuery Sandbox Telemetry",
        "rows": [fallback_row],
    }


async def synthesize_cloud_tts(text: str, language: str, access_token: Optional[str]) -> Optional[str]:
    """Synthesize Neural2 MP3 audio via Google Cloud Text-to-Speech using Cloud Run IAM token."""
    if not access_token or not text.strip() or os.getenv("OPSPULSE_OFFLINE") == "1":
        return None
    is_hindi = language.startswith("hi")
    voice_cfg = (
        {"languageCode": "hi-IN", "name": "hi-IN-Neural2-A"}
        if is_hindi
        else {"languageCode": "en-IN", "name": "en-IN-Neural2-A"}
    )
    body = {
        "input": {"text": text[:900]},
        "voice": voice_cfg,
        "audioConfig": {"audioEncoding": "MP3", "speakingRate": 1.05},
    }
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                "https://texttospeech.googleapis.com/v1/text:synthesize",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                },
                json=body,
            )
            resp.raise_for_status()
            return resp.json().get("audioContent")
    except Exception:
        return None


def build_a2a_agent_card(base_url: str) -> Dict[str, Any]:
    """Standard Agent2Agent (A2A) Agent Card describing OpsPulse Live capabilities."""
    clean_base = base_url.rstrip("/")
    return {
        "name": "OpsPulse Live",
        "description": (
            "Multimodal voice-driven, policy-governed enterprise incident, live canary self-healing, "
            "and multi-system workflow agent powered by Gemini Enterprise, ADK, and A2A."
        ),
        "url": clean_base,
        "version": "2.0.0",
        "protocol": "A2A/1.0",
        "capabilities": {
            "streaming": True,
            "realtimeAudio": True,
            "multimodalVision": True,
            "neuralTTS": True,
            "bargeIn": True,
            "humanInTheLoop": True,
            "languages": ["en-IN", "hi-Latn", "hi-IN"],
        },
        "agents": [
            {
                "id": "commander-agent",
                "role": "Gemini Live Voice & Multimodal Vision Ingress Supervisor",
                "endpoint": f"{clean_base}/ws/gemini-live",
            },
            {
                "id": "triage-knowledge-agent",
                "role": "BigQuery Telemetry, Vision RCA & Knowledge Catalog Investigator",
                "endpoint": f"{clean_base}/api/analyze-screenshot",
            },
            {
                "id": "policy-guardrail-agent",
                "role": "Dynamic Policy-as-Code & Voice HITL Gatekeeper",
                "endpoint": f"{clean_base}/api/policy-config",
            },
            {
                "id": "workflow-execution-agent",
                "role": "Live Canary Rollback, Jira, GitHub Issues, Webhook & SHA-256 Ledger Executor",
                "endpoint": f"{clean_base}/demo-target/checkout",
            },
        ],
        "skills": [
            {
                "id": "multimodal_vision_triage",
                "name": "Multimodal Screenshot & Log Root-Cause Analysis",
                "description": "Analyze error screenshots via Gemini Vision and trigger governed mitigation.",
            },
            {
                "id": "triage_incident",
                "name": "Voice BigQuery Incident Triage",
                "description": "Investigate P1/P2 anomalies across BigQuery metrics and runbooks.",
            },
            {
                "id": "policy_gated_rollback",
                "name": "Policy-Gated Live Canary Self-Healing",
                "description": "Evaluate dynamic blast radius and enforce Voice HITL confirmation before rollback.",
            },
        ],
    }
