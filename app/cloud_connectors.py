"""Optional Google Cloud & SaaS connectors (BigQuery, Firestore, Slack Webhook, A2A Agent Card)."""

from __future__ import annotations

import os
from typing import Any, Dict, List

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
        "slack_webhook_configured": bool(os.getenv("SLACK_WEBHOOK_URL", "").strip()),
        "offline_mode": os.getenv("OPSPULSE_OFFLINE") == "1",
    }


def post_slack_webhook(channel: str, text: str) -> bool:
    """Send a real Slack notification if SLACK_WEBHOOK_URL is configured and online."""
    webhook = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    if not webhook or os.getenv("OPSPULSE_OFFLINE") == "1":
        return False
    try:
        with httpx.Client(timeout=3.0) as client:
            resp = client.post(webhook, json={"text": f"[{channel}] {text}"})
            return resp.status_code < 300
    except Exception:
        return False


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

            client = bigquery.Client(project=os.getenv("GCP_PROJECT_ID") or None)
            rows = [dict(row.items()) for row in client.query(sql).result(timeout=5.0)]
            if rows:
                return {
                    "source": "Google Cloud BigQuery (LIVE)",
                    "rows": rows,
                }
        except Exception:
            pass

    return {
        "source": "BigQuery Sandbox Telemetry",
        "rows": [fallback_row],
    }


def build_a2a_agent_card(base_url: str) -> Dict[str, Any]:
    """Standard Agent2Agent (A2A) Agent Card describing OpsPulse Live capabilities."""
    clean_base = base_url.rstrip("/")
    return {
        "name": "OpsPulse Live",
        "description": (
            "Voice-driven, policy-governed enterprise incident, compliance, and multi-system "
            "approval agent powered by Gemini Live API, Google Cloud ADK, and A2A."
        ),
        "url": clean_base,
        "version": "1.0.0",
        "protocol": "A2A/1.0",
        "capabilities": {
            "streaming": True,
            "realtimeAudio": True,
            "bargeIn": True,
            "humanInTheLoop": True,
            "languages": ["en-IN", "hi-Latn", "hi-IN"],
        },
        "agents": [
            {
                "id": "commander-agent",
                "role": "Gemini Live Voice Ingress & Multilingual Supervisor",
                "endpoint": f"{clean_base}/ws/gemini-live",
            },
            {
                "id": "triage-knowledge-agent",
                "role": "BigQuery Telemetry & Knowledge Catalog Investigator",
                "endpoint": f"{clean_base}/api/voice-command",
            },
            {
                "id": "policy-guardrail-agent",
                "role": "Deterministic Policy-as-Code & Voice HITL Gatekeeper",
                "endpoint": f"{clean_base}/api/approve",
            },
            {
                "id": "workflow-execution-agent",
                "role": "Atomic Jira, Slack, Deployment Rollback & SHA-256 Ledger Executor",
                "endpoint": f"{clean_base}/api/state",
            },
        ],
        "skills": [
            {
                "id": "triage_incident",
                "name": "Voice BigQuery Incident Triage",
                "description": "Investigate P1/P2 anomalies across BigQuery metrics and runbooks.",
            },
            {
                "id": "policy_gated_rollback",
                "name": "Policy-Gated Production Rollback",
                "description": "Evaluate blast radius and enforce Voice HITL confirmation before rollback.",
            },
            {
                "id": "multi_system_ticketing",
                "name": "Automated Jira & Slack Orchestration",
                "description": "Create Jira tickets, notify Slack war rooms, and seal SHA-256 audit entries.",
            },
        ],
    }
