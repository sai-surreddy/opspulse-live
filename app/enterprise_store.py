"""Simulated & Live Enterprise Data Plane (BigQuery, Jira, Slack, Target Canary, Audit Ledger)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.models import AuditEntry, PendingApproval, PolicyConfig


class EnterpriseSandboxStore:
    """Enterprise state backing BigQuery analytics, live target canary, Jira, Slack, and Audit Ledger."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.incidents: List[Dict[str, Any]] = [
            {
                "incident_id": "INC-2048",
                "service": "upi-checkout-gateway",
                "region": "asia-south1 (Mumbai)",
                "severity": "P1",
                "error_rate_pct": 14.8,
                "p99_latency_ms": 2840,
                "revenue_at_risk_inr_per_min": 48000,
                "suspected_commit": "rel-v4.19.2 (Redis connection pool change)",
                "sla_breach_in_mins": 6,
                "runbook_id": "RB-UPI-04",
                "recommended_action": "Rollback upi-checkout-gateway to rel-v4.19.1, scale read-replicas +2, and notify VP Ops.",
                "status": "OPEN",
            },
            {
                "incident_id": "INC-2049",
                "service": "invoice-gst-sync",
                "region": "asia-south2 (Delhi)",
                "severity": "P2",
                "error_rate_pct": 4.2,
                "p99_latency_ms": 960,
                "revenue_at_risk_inr_per_min": 6500,
                "suspected_commit": "rel-v2.8.0 (GSTN timeout config)",
                "sla_breach_in_mins": 28,
                "runbook_id": "RB-GST-11",
                "recommended_action": "Switch GSTN retry backoff to exponential mode and open vendor ticket.",
                "status": "OPEN",
            },
        ]

        self.runbooks: Dict[str, Dict[str, Any]] = {
            "RB-UPI-04": {
                "title": "UPI Checkout Gateway High Error-Rate Mitigation",
                "owner": "Payments SRE",
                "steps": [
                    "Verify error spike in BigQuery telemetry table `prod_ops.gateway_metrics_1m`.",
                    "Check recent deployment manifest `rel-v4.19.2`.",
                    "Require VP/Lead Voice HITL approval before production rollback.",
                    "Create P1 Jira incident, post #war-room-payments Slack alert, page Secondary On-Call.",
                ],
            },
            "RB-GST-11": {
                "title": "GST Invoice Sync Timeout Recovery",
                "owner": "FinOps Platform",
                "steps": [
                    "Inspect BigQuery queue lag in `finops.gst_dispatch_lag`.",
                    "Update backoff policy in non-destructive config.",
                    "Log Jira ticket and notify #finops-alerts.",
                ],
            },
        }

        self.jira_tickets: List[Dict[str, Any]] = []
        self.slack_messages: List[Dict[str, Any]] = [
            {
                "channel": "#war-room-payments",
                "author": "CloudMonitoring-Bot",
                "timestamp": "19:42 IST",
                "text": "[ALERT] `upi-checkout-gateway` 5xx rate crossed 14.8% in asia-south1. SLA breach in 6 mins.",
            }
        ]
        self.deployments: Dict[str, str] = {
            "upi-checkout-gateway": "rel-v4.19.2",
            "invoice-gst-sync": "rel-v2.8.0",
        }
        self.target_service_state: Dict[str, Any] = {
            "endpoint": "/demo-target/checkout",
            "version": "rel-v4.19.2",
            "chaos_active": True,
            "last_http_status": 500,
            "last_latency_ms": 1240,
            "probes_ok": 0,
            "probes_failed": 1,
        }
        self.policy_config = PolicyConfig()
        self.custom_webhook_url: str = ""
        self.pending_approvals: Dict[str, PendingApproval] = {}
        self.audit_ledger: List[AuditEntry] = []
        self.last_barge_in: Optional[Dict[str, Any]] = None
        self.telemetry_series: List[Dict[str, Any]] = [
            {"label": "-5m", "error_pct": 0.6, "p99_ms": 165},
            {"label": "-4m", "error_pct": 1.9, "p99_ms": 340},
            {"label": "-3m", "error_pct": 7.4, "p99_ms": 1480},
            {"label": "-2m", "error_pct": 13.9, "p99_ms": 2610},
            {"label": "-1m", "error_pct": 14.8, "p99_ms": 2840},
        ]

        self.append_audit(
            actor="SystemBootstrap",
            event_type="SANDBOX_INITIALIZED",
            summary="Enterprise BigQuery, Live Target Canary, Runbook, Jira, and Slack sandboxes online.",
            metadata={"incidents_loaded": len(self.incidents)},
        )

    def append_audit(
        self,
        actor: str,
        event_type: str,
        summary: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AuditEntry:
        seq = len(self.audit_ledger) + 1
        prev_hash = self.audit_ledger[-1].evidence_hash if self.audit_ledger else "GENESIS"
        ts = datetime.now(timezone.utc).isoformat()
        payload_str = json.dumps(
            {
                "seq": seq,
                "prev_hash": prev_hash,
                "actor": actor,
                "event_type": event_type,
                "summary": summary,
                "metadata": metadata or {},
            },
            sort_keys=True,
        )
        evidence_hash = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()[:16]
        entry = AuditEntry(
            seq=seq,
            timestamp=ts,
            actor=actor,
            event_type=event_type,
            summary=summary,
            evidence_hash=evidence_hash,
            metadata=metadata or {},
        )
        self.audit_ledger.append(entry)
        try:
            from app.cloud_connectors import write_firestore_audit

            write_firestore_audit(entry.model_dump())
        except Exception:
            pass
        return entry

    def snapshot(self) -> Dict[str, Any]:
        mitigated_count = sum(1 for i in self.incidents if i["status"] == "MITIGATED")
        return {
            "incidents": self.incidents,
            "deployments": self.deployments,
            "target_service": self.target_service_state,
            "policy_config": self.policy_config.model_dump(),
            "custom_webhook_configured": bool(self.custom_webhook_url.strip()),
            "jira_tickets": self.jira_tickets,
            "slack_messages": self.slack_messages,
            "pending_approvals": [p.model_dump() for p in self.pending_approvals.values()],
            "audit_ledger": [a.model_dump() for a in reversed(self.audit_ledger[-15:])],
            "last_barge_in": self.last_barge_in,
            "telemetry_series": self.telemetry_series[-10:],
            "metrics": {
                "mttr_saved_mins": round(mitigated_count * 38.5, 1),
                "audit_entries": len(self.audit_ledger),
                "mitigated_incidents": mitigated_count,
            },
        }
