"""ADK + A2A Multi-Agent Orchestrator for OpsPulse Live."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.enterprise_store import EnterpriseSandboxStore
from app.models import (
    A2AMessage,
    AgentRole,
    ApprovalDecisionRequest,
    PendingApproval,
    PolicyAssessment,
    PolicyConfig,
    RiskTier,
    WorkflowResponse,
)


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


class GeminiCommanderBridge:
    """Calls Vertex AI (Cloud Run IAM), Vertex Express (AQ.), or AI Studio (AIza) Gemini REST API."""

    def __init__(self) -> None:
        self.api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        self.gcp_project = os.getenv("GCP_PROJECT_ID", "").strip()
        self.gcp_region = os.getenv("GCP_REGION", "asia-south1").strip()
        self.last_error: Optional[str] = None

    def _build_endpoint_and_headers(self) -> Tuple[str, Dict[str, str]]:
        return self._candidate_requests()[0]

    def _candidate_requests(self, access_token: Optional[str] = None) -> List[Tuple[str, Dict[str, str]]]:
        candidates: List[Tuple[str, Dict[str, str]]] = []
        models = list(dict.fromkeys([self.model, "gemini-3-flash-preview", "gemini-2.5-flash", "gemini-2.0-flash"]))
        if access_token and self.gcp_project:
            bearer = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            }
            for model in models:
                # Try global Vertex AI endpoint first, then us-central1, then configured region
                candidates.append(
                    (
                        f"https://aiplatform.googleapis.com/v1/projects/"
                        f"{self.gcp_project}/locations/global/publishers/google/models/"
                        f"{model}:generateContent",
                        bearer,
                    )
                )
                for reg in dict.fromkeys(["us-central1", self.gcp_region]):
                    if reg and reg != "global":
                        candidates.append(
                            (
                                f"https://{reg}-aiplatform.googleapis.com/v1/projects/"
                                f"{self.gcp_project}/locations/{reg}/publishers/google/models/"
                                f"{model}:generateContent",
                                bearer,
                            )
                        )

        if self.api_key:
            headers = {
                "x-goog-api-key": self.api_key,
                "Content-Type": "application/json",
            }
            ai_studio = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.model}:generateContent",
                headers,
            )
            vertex_express = (
                "https://aiplatform.googleapis.com/v1/publishers/google/models/"
                f"{self.model}:generateContent",
                headers,
            )
            if self.api_key.startswith("AQ."):
                candidates.extend([vertex_express, ai_studio])
            else:
                candidates.extend([ai_studio, vertex_express])
        return candidates

    async def _fetch_cloud_run_token(self, client: httpx.AsyncClient) -> Optional[str]:
        if not (self.gcp_project and os.getenv("K_SERVICE")):
            return None
        try:
            resp = await client.get(
                "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
                headers={"Metadata-Flavor": "Google"},
                timeout=1.5,
            )
            resp.raise_for_status()
            return resp.json().get("access_token")
        except Exception:
            return None

    async def fetch_access_token(self) -> Optional[str]:
        if not (self.gcp_project and os.getenv("K_SERVICE")) or os.getenv("OPSPULSE_OFFLINE") == "1":
            return None
        async with httpx.AsyncClient(timeout=2.0) as client:
            return await self._fetch_cloud_run_token(client)

    async def post_gemini_json(self, body: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], bool]:
        errors: List[str] = []
        timeout = httpx.Timeout(12.0, connect=3.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            token = await self._fetch_cloud_run_token(client)
            for url, headers in self._candidate_requests(access_token=token):
                try:
                    resp = await client.post(url, headers=headers, json=body)
                    resp.raise_for_status()
                    data = resp.json()
                    text = data["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(text)
                    self.last_error = None
                    return parsed, True
                except Exception as exc:
                    errors.append(f"{url.split('/')[2]}: {type(exc).__name__} {str(exc)[:140]}")
        self.last_error = " | ".join(errors) if errors else None
        return None, False

    async def extract_intent(
        self,
        transcript: str,
        active_incidents: List[Dict[str, Any]],
        has_pending: bool,
        runbooks: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Dict[str, Any], bool]:
        fallback = self._deterministic_intent(transcript, has_pending, active_incidents, runbooks)
        has_cloud_iam = bool(self.gcp_project and os.getenv("K_SERVICE"))
        if (not self.api_key and not has_cloud_iam) or os.getenv("OPSPULSE_OFFLINE") == "1":
            return fallback, False

        system_prompt = (
            "You are the Commander Agent of OpsPulse Live (Gemini Enterprise Voice Ops). "
            "Given an operator's English/Hindi/Hinglish voice command and live enterprise telemetry/runbooks, "
            "return strict JSON with keys: "
            "action_type ('triage'|'rollback_and_notify'|'create_ticket'|'approve_pending'|'reject_pending'|'status_summary'|'qa_query'), "
            "target_incident ('INC-2048'|'INC-2049'|null), "
            "detected_language ('en-IN'|'hi-Latn'|'hi-IN'), "
            "operator_summary (short 1-sentence summary), "
            "spoken_reply (concise 1-2 sentence voice response strictly grounded in the provided incidents and runbooks, matching the user's language)."
        )
        user_prompt = json.dumps(
            {
                "transcript": transcript,
                "has_pending_approval": has_pending,
                "incidents": active_incidents,
                "runbooks": runbooks or {},
            }
        )
        body = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        parsed, ok = await self.post_gemini_json(body)
        if ok and isinstance(parsed, dict) and "action_type" in parsed:
            return parsed, True
        return fallback, False

    def _deterministic_intent(
        self,
        transcript: str,
        has_pending: bool,
        active_incidents: Optional[List[Dict[str, Any]]] = None,
        runbooks: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        lower = transcript.lower()
        hinglish_markers = ("karo", "banao", "haan", "ruko", "batao", "kya", "chalu", "band", "dikhao", "kyu")
        detected_language = "hi-Latn" if any(w in lower for w in hinglish_markers) else "en-IN"

        if has_pending and any(w in lower for w in ("confirm", "approve", "haan", "yes", "proceed", "kar do")):
            return {
                "action_type": "approve_pending",
                "target_incident": None,
                "detected_language": detected_language,
                "operator_summary": "Operator confirmed pending voice approval.",
            }
        if has_pending and any(w in lower for w in ("reject", "cancel", "deny", "mat karo", "nahi", "abort")):
            return {
                "action_type": "reject_pending",
                "target_incident": None,
                "detected_language": detected_language,
                "operator_summary": "Operator rejected pending voice approval.",
            }

        target = "INC-2049" if ("2049" in lower or "gst" in lower or "invoice" in lower) else "INC-2048"

        if any(w in lower for w in ("rollback", "mitigate", "fix", "recover", "hotfix", "escalate", "p1")):
            action_type = "rollback_and_notify"
        elif any(w in lower for w in ("ticket", "jira", "slack", "notify", "banao")):
            action_type = "create_ticket"
        elif any(w in lower for w in ("status", "summary", "kya chal", "overview", "list")):
            action_type = "status_summary"
        elif any(w in lower for w in ("why", "cause", "reason", "redis", "runbook", "explain", "how", "kyu", "steps")):
            action_type = "qa_query"
        else:
            action_type = "triage"

        spoken_reply = None
        if action_type == "qa_query" and active_incidents:
            inc = next((i for i in active_incidents if i["incident_id"] == target), active_incidents[0])
            rb = (runbooks or {}).get(inc.get("runbook_id", ""), {})
            steps = "; ".join(rb.get("steps", [])[:2])
            spoken_reply = (
                f"{inc['incident_id']} on {inc['service']} is triggered by {inc['suspected_commit']}, "
                f"causing {inc['error_rate_pct']} percent errors and {inc['revenue_at_risk_inr_per_min']} rupees per minute risk. "
                f"Runbook {inc['runbook_id']} ({rb.get('title', 'Mitigation')}): {steps}."
            )

        return {
            "action_type": action_type,
            "target_incident": target,
            "detected_language": detected_language,
            "operator_summary": f"Parsed {action_type} for {target}.",
            "spoken_reply": spoken_reply,
        }


class TriageKnowledgeAgent:
    """Queries BigQuery telemetry (live or sandbox) & Knowledge Catalog runbooks."""

    def investigate(self, store: EnterpriseSandboxStore, incident_id: Optional[str]) -> Dict[str, Any]:
        from app.cloud_connectors import query_bigquery_telemetry

        incident = next(
            (i for i in store.incidents if i["incident_id"] == incident_id),
            store.incidents[0],
        )
        runbook = store.runbooks.get(incident["runbook_id"], {})
        bigquery_sql = (
            "SELECT service, ROUND(AVG(error_rate),2) AS err_pct, "
            "APPROX_QUANTILES(latency_ms, 100)[OFFSET(99)] AS p99_ms "
            f"FROM `prod_ops.gateway_metrics_1m` WHERE service='{incident['service']}' "
            "AND ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 15 MINUTE) GROUP BY service;"
        )
        fallback_row = {
            "service": incident["service"],
            "err_pct": incident["error_rate_pct"],
            "p99_ms": incident["p99_latency_ms"],
        }
        bq_result = query_bigquery_telemetry(bigquery_sql, fallback_row)
        return {
            "incident": incident,
            "runbook": runbook,
            "bigquery_sql": bigquery_sql,
            "bigquery_source": bq_result["source"],
            "bigquery_rows": bq_result["rows"],
        }


class PolicyGuardrailAgent:
    """Deterministic Policy-as-Code & Blast-Radius Risk Assessor."""

    def evaluate(
        self, action_type: str, incident: Dict[str, Any], policy_config: Optional[PolicyConfig] = None
    ) -> PolicyAssessment:
        cfg = policy_config or PolicyConfig()
        rev_risk = int(incident.get("revenue_at_risk_inr_per_min", 0))
        is_read_only = action_type in ("status_summary", "triage", "qa_query")

        if action_type == "rollback_and_notify" or (
            not is_read_only and (incident["severity"] == "P1" or rev_risk >= cfg.hitl_revenue_threshold_inr_per_min)
        ):
            return PolicyAssessment(
                risk_tier=RiskTier.HIGH,
                requires_hitl=True,
                policy_rule=f"POL-PROD-01: Revenue Risk >= INR {cfg.hitl_revenue_threshold_inr_per_min}/min or Prod Rollback",
                blast_radius=f"Production service `{incident['service']}` ({incident['region']}) — INR {rev_risk}/min impact",
                rationale="Production mutation exceeds autonomous policy threshold; Voice HITL confirmation required.",
            )

        if action_type == "create_ticket":
            requires_hitl = not cfg.auto_execute_medium_tickets
            return PolicyAssessment(
                risk_tier=RiskTier.MEDIUM,
                requires_hitl=requires_hitl,
                policy_rule="POL-OPS-03: Automated Non-Destructive Ticketing",
                blast_radius=f"Creates Jira & Slack thread for {incident['incident_id']} (read/notify only).",
                rationale=(
                    "Agent Designer policy set to require HITL for medium tickets."
                    if requires_hitl
                    else "No production state mutation; safe for autonomous A2A execution."
                ),
            )

        return PolicyAssessment(
            risk_tier=RiskTier.LOW,
            requires_hitl=False,
            policy_rule="POL-READ-01: Zero-Copy Knowledge & BigQuery Inspection",
            blast_radius="Read-only telemetry & runbook lookup.",
            rationale="Zero mutation risk; permitted automatically.",
        )


class WorkflowExecutionAgent:
    """Executes approved actions across Jira, Slack, Deployment Controller, and Audit Ledger."""

    def execute_ticket_and_notify(
        self, store: EnterpriseSandboxStore, incident: Dict[str, Any], operator: str, include_rollback: bool
    ) -> List[str]:
        actions: List[str] = []
        ticket_id = f"OPS-{101 + len(store.jira_tickets)}"
        ticket = {
            "ticket_id": ticket_id,
            "incident_id": incident["incident_id"],
            "service": incident["service"],
            "priority": incident["severity"],
            "summary": f"[{incident['severity']}] {incident['service']}: {incident['recommended_action']}",
            "assignee": "sre-oncall-india",
            "status": "MITIGATED" if include_rollback else "IN_PROGRESS",
            "created_at": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
        }
        store.jira_tickets.append(ticket)
        actions.append(f"Created Jira ticket {ticket_id} ({ticket['priority']})")

        if include_rollback and incident["service"] == "upi-checkout-gateway":
            store.deployments["upi-checkout-gateway"] = "rel-v4.19.1 (ROLLED BACK)"
            incident["status"] = "MITIGATED"
            incident["error_rate_pct"] = 0.4
            incident["p99_latency_ms"] = 142
            store.target_service_state.update(
                {
                    "version": "rel-v4.19.1",
                    "chaos_active": False,
                    "last_http_status": 200,
                    "last_latency_ms": 38,
                    "probes_ok": store.target_service_state.get("probes_ok", 0) + 1,
                }
            )
            store.telemetry_series.append({"label": "Rollback", "error_pct": 2.1, "p99_ms": 420})
            store.telemetry_series.append({"label": "Now", "error_pct": 0.4, "p99_ms": 142})
            actions.append("Rolled back live /demo-target/checkout -> rel-v4.19.1 (HTTP 500 -> 200 OK, err 0.4%)")
        elif include_rollback:
            incident["status"] = "MITIGATED"
            store.telemetry_series.append({"label": "Now", "error_pct": 0.5, "p99_ms": 150})
            actions.append(f"Applied automated mitigation runbook {incident['runbook_id']} on {incident['service']}")

        slack_msg = {
            "channel": "#war-room-payments" if incident["severity"] == "P1" else "#finops-alerts",
            "author": "OpsPulse Live (A2A)",
            "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
            "text": (
                f"{'[MITIGATED]' if include_rollback else '[TRIAGED]'} {incident['incident_id']} "
                f"(`{incident['service']}`) — Jira `{ticket_id}` created by `{operator}`."
            ),
        }
        store.slack_messages.append(slack_msg)
        try:
            from app.cloud_connectors import create_github_issue, post_slack_webhook

            sent_live = post_slack_webhook(
                slack_msg["channel"], slack_msg["text"], webhook_override=store.custom_webhook_url or None
            )
            gh_url = create_github_issue(
                f"[{incident['severity']}] {incident['incident_id']} — {incident['service']}",
                f"Automated A2A Incident by OpsPulse Live.\n\n- Ticket: `{ticket_id}`\n- Action: {incident['recommended_action']}",
            )
        except Exception:
            sent_live = False
            gh_url = None
        slack_note = f"Posted update to Slack {slack_msg['channel']}" + (
            " (live webhook)" if sent_live else ""
        )
        actions.append(slack_note)
        if gh_url:
            actions.append(f"Opened GitHub Issue: {gh_url}")

        store.append_audit(
            actor=AgentRole.EXECUTION.value,
            event_type="WORKFLOW_EXECUTED",
            summary=" | ".join(actions),
            metadata={"incident_id": incident["incident_id"], "ticket_id": ticket_id, "rollback": include_rollback},
        )
        return actions


class OpsPulseOrchestrator:
    """Coordinates Gemini Commander, Triage, Policy Guardrail, and Execution over A2A."""

    def __init__(self, store: EnterpriseSandboxStore) -> None:
        self.store = store
        self.gemini = GeminiCommanderBridge()
        self.triage = TriageKnowledgeAgent()
        self.guardrail = PolicyGuardrailAgent()
        self.executor = WorkflowExecutionAgent()

    async def handle_voice_command(
        self, transcript: str, operator: str = "oncall-lead@enterprise.in"
    ) -> WorkflowResponse:
        session_id = _new_id("SES")
        has_pending = len(self.store.pending_approvals) > 0
        intent, used_gemini = await self.gemini.extract_intent(
            transcript, self.store.incidents, has_pending, runbooks=self.store.runbooks
        )
        action_type = intent.get("action_type", "triage")
        detected_language = intent.get("detected_language", "en-IN")
        gemini_spoken_reply = intent.get("spoken_reply")

        self.store.append_audit(
            actor=operator,
            event_type="VOICE_COMMAND_RECEIVED",
            summary=transcript,
            metadata={"session_id": session_id, "action_type": action_type, "used_gemini": used_gemini},
        )

        # Handle spoken approval/rejection if pending
        if action_type == "approve_pending" and has_pending:
            pending_id = next(iter(self.store.pending_approvals.keys()))
            return self.handle_approval(
                ApprovalDecisionRequest(
                    approval_id=pending_id,
                    decision="approve",
                    spoken_confirmation=transcript,
                    operator=operator,
                ),
                detected_language=detected_language,
                used_gemini=used_gemini,
                session_id=session_id,
            )

        if action_type == "reject_pending" and has_pending:
            pending_id = next(iter(self.store.pending_approvals.keys()))
            return self.handle_approval(
                ApprovalDecisionRequest(
                    approval_id=pending_id,
                    decision="reject",
                    spoken_confirmation=transcript,
                    operator=operator,
                ),
                detected_language=detected_language,
                used_gemini=used_gemini,
                session_id=session_id,
            )

        a2a_trace: List[A2AMessage] = []

        # Step 1: Commander -> Triage Agent
        triage_result = self.triage.investigate(self.store, intent.get("target_incident"))
        incident = triage_result["incident"]
        a2a_trace.append(
            A2AMessage(
                id=_new_id("A2A"),
                sender=AgentRole.COMMANDER,
                recipient=AgentRole.TRIAGE,
                intent=f"Investigate {incident['incident_id']} via BigQuery & Knowledge Catalog",
                payload={
                    "service": incident["service"],
                    "error_rate_pct": incident["error_rate_pct"],
                    "revenue_at_risk_inr_per_min": incident["revenue_at_risk_inr_per_min"],
                    "bigquery_sql": triage_result["bigquery_sql"],
                    "bigquery_source": triage_result.get("bigquery_source"),
                    "bigquery_rows": triage_result.get("bigquery_rows"),
                },
            )
        )

        # Step 2: Triage -> Policy Guardrail Agent
        policy = self.guardrail.evaluate(action_type, incident, self.store.policy_config)
        a2a_trace.append(
            A2AMessage(
                id=_new_id("A2A"),
                sender=AgentRole.TRIAGE,
                recipient=AgentRole.GUARDRAIL,
                intent=f"Evaluate policy & blast radius for {action_type}",
                payload=policy.model_dump(),
            )
        )

        # Step 3: Policy Gate -> either pause for Voice HITL or execute immediately
        if policy.requires_hitl:
            approval_id = _new_id("APR")
            planned = [
                f"Rollback `{incident['service']}` from `rel-v4.19.2` to `rel-v4.19.1`",
                f"Create {incident['severity']} Jira incident & link BigQuery evidence",
                "Broadcast mitigation summary to #war-room-payments on Slack",
            ]
            spoken_prompt = (
                f"Triage complete for {incident['incident_id']} on {incident['service']}. "
                f"Error rate is {incident['error_rate_pct']} percent, risking {incident['revenue_at_risk_inr_per_min']} rupees per minute, "
                f"caused by {incident['suspected_commit']}. "
                f"Policy Guardrail flagged HIGH risk. Say 'Confirm Approve' or click Approve to execute rollback, Jira, and Slack alert."
            )
            if detected_language == "hi-Latn":
                spoken_prompt = (
                    f"{incident['incident_id']} ({incident['service']}) mein error rate {incident['error_rate_pct']} percent hai "
                    f"aur {incident['revenue_at_risk_inr_per_min']} rupaye per minute risk par hain. "
                    f"Policy Guardrail ne HIGH risk flag kiya hai. Rollback aur Jira/Slack update chalane ke liye 'Haan Approve' bolein ya Approve dabayein."
                )

            pending = PendingApproval(
                approval_id=approval_id,
                incident_id=incident["incident_id"],
                action_summary=f"Rollback {incident['service']} + P1 Jira + Slack #war-room-payments",
                spoken_prompt=spoken_prompt,
                policy=policy,
                planned_actions=planned,
            )
            self.store.pending_approvals[approval_id] = pending
            self.store.append_audit(
                actor=AgentRole.GUARDRAIL.value,
                event_type="HITL_APPROVAL_REQUIRED",
                summary=f"Paused {action_type} on {incident['incident_id']} pending voice confirmation ({approval_id}).",
                metadata=policy.model_dump(),
            )
            a2a_trace.append(
                A2AMessage(
                    id=_new_id("A2A"),
                    sender=AgentRole.GUARDRAIL,
                    recipient=AgentRole.COMMANDER,
                    intent="Hold execution — Voice HITL confirmation required",
                    payload={"approval_id": approval_id, "planned_actions": planned},
                    status="AWAITING_HITL",
                )
            )
            return WorkflowResponse(
                session_id=session_id,
                spoken_reply=spoken_prompt,
                detected_language=detected_language,
                used_gemini_api=used_gemini,
                a2a_trace=a2a_trace,
                policy_assessment=policy,
                pending_approval=pending,
                executed_actions=[],
                state_snapshot=self.store.snapshot(),
            )

        executed: List[str] = []
        if action_type == "create_ticket":
            executed = self.executor.execute_ticket_and_notify(
                self.store, incident, operator=operator, include_rollback=False
            )
            a2a_trace.append(
                A2AMessage(
                    id=_new_id("A2A"),
                    sender=AgentRole.GUARDRAIL,
                    recipient=AgentRole.EXECUTION,
                    intent="Policy cleared (MEDIUM) — create Jira & notify Slack",
                    payload={"executed_actions": executed},
                )
            )
            reply = f"Done. Policy cleared for {incident['incident_id']}. " + "; ".join(executed) + "."
        elif action_type == "status_summary":
            open_count = sum(1 for i in self.store.incidents if i["status"] == "OPEN")
            reply = gemini_spoken_reply or (
                f"There are {open_count} open incidents. Highest priority is {self.store.incidents[0]['incident_id']} "
                f"on {self.store.incidents[0]['service']} at {self.store.incidents[0]['error_rate_pct']} percent error rate."
            )
        elif action_type == "qa_query":
            reply = gemini_spoken_reply or (
                f"{incident['incident_id']} ({incident['service']}) is caused by {incident['suspected_commit']}. "
                f"Recommended mitigation: {incident['recommended_action']}"
            )
        else:
            reply = gemini_spoken_reply or (
                f"BigQuery triage for {incident['incident_id']} ({incident['service']}): "
                f"error rate {incident['error_rate_pct']} percent, p99 latency {incident['p99_latency_ms']} milliseconds, "
                f"suspected commit {incident['suspected_commit']}. Recommended action: {incident['recommended_action']}"
            )

        return WorkflowResponse(
            session_id=session_id,
            spoken_reply=reply,
            detected_language=detected_language,
            used_gemini_api=used_gemini,
            a2a_trace=a2a_trace,
            policy_assessment=policy,
            pending_approval=None,
            executed_actions=executed,
            state_snapshot=self.store.snapshot(),
        )

    def handle_approval(
        self,
        req: ApprovalDecisionRequest,
        detected_language: str = "en-IN",
        used_gemini: bool = False,
        session_id: Optional[str] = None,
    ) -> WorkflowResponse:
        sid = session_id or _new_id("SES")
        pending = self.store.pending_approvals.pop(req.approval_id, None)
        if not pending:
            return WorkflowResponse(
                session_id=sid,
                spoken_reply="No matching pending approval found.",
                detected_language=detected_language,
                used_gemini_api=used_gemini,
                a2a_trace=[],
                state_snapshot=self.store.snapshot(),
            )

        incident = next(
            (i for i in self.store.incidents if i["incident_id"] == pending.incident_id),
            self.store.incidents[0],
        )

        if req.decision.lower() != "approve":
            self.store.append_audit(
                actor=req.operator,
                event_type="HITL_REJECTED",
                summary=f"Rejected {pending.approval_id} for {pending.incident_id}.",
                metadata={"spoken_confirmation": req.spoken_confirmation},
            )
            return WorkflowResponse(
                session_id=sid,
                spoken_reply=f"Understood. Cancelled rollback for {pending.incident_id}. No production changes were made.",
                detected_language=detected_language,
                used_gemini_api=used_gemini,
                a2a_trace=[
                    A2AMessage(
                        id=_new_id("A2A"),
                        sender=AgentRole.COMMANDER,
                        recipient=AgentRole.GUARDRAIL,
                        intent="Operator rejected HITL approval — aborted safely",
                        payload={"approval_id": req.approval_id},
                        status="ABORTED",
                    )
                ],
                policy_assessment=pending.policy,
                state_snapshot=self.store.snapshot(),
            )

        executed = self.executor.execute_ticket_and_notify(
            self.store, incident, operator=req.operator, include_rollback=True
        )
        self.store.append_audit(
            actor=req.operator,
            event_type="HITL_APPROVED",
            summary=f"Voice-confirmed {pending.approval_id} for {pending.incident_id}.",
            metadata={"spoken_confirmation": req.spoken_confirmation or "UI/Voice Approve"},
        )
        a2a_trace = [
            A2AMessage(
                id=_new_id("A2A"),
                sender=AgentRole.COMMANDER,
                recipient=AgentRole.GUARDRAIL,
                intent="Voice HITL confirmation verified",
                payload={"approval_id": req.approval_id, "operator": req.operator},
            ),
            A2AMessage(
                id=_new_id("A2A"),
                sender=AgentRole.GUARDRAIL,
                recipient=AgentRole.EXECUTION,
                intent="Execute approved production rollback, Jira & Slack workflow",
                payload={"executed_actions": executed},
            ),
        ]
        reply = (
            f"Approval verified. Executed {len(executed)} enterprise actions for {pending.incident_id}: "
            + "; ".join(executed)
            + "."
        )
        return WorkflowResponse(
            session_id=sid,
            spoken_reply=reply,
            detected_language=detected_language,
            used_gemini_api=used_gemini,
            a2a_trace=a2a_trace,
            policy_assessment=pending.policy,
            executed_actions=executed,
            state_snapshot=self.store.snapshot(),
        )

    async def handle_barge_in(
        self, reason: str, new_transcript: Optional[str], operator: str = "oncall-lead@enterprise.in"
    ) -> WorkflowResponse:
        self.store.last_barge_in = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "reason": reason,
            "new_transcript": new_transcript,
        }
        self.store.append_audit(
            actor=operator,
            event_type="BARGE_IN_INTERRUPT",
            summary=f"Operator barged in mid-utterance: {reason}",
            metadata={"new_transcript": new_transcript},
        )
        if new_transcript and new_transcript.strip():
            return await self.handle_voice_command(new_transcript.strip(), operator=operator)

        return WorkflowResponse(
            session_id=_new_id("SES"),
            spoken_reply="Audio output interrupted. Listening for your updated instruction.",
            detected_language="en-IN",
            used_gemini_api=False,
            a2a_trace=[
                A2AMessage(
                    id=_new_id("A2A"),
                    sender=AgentRole.COMMANDER,
                    recipient=AgentRole.COMMANDER,
                    intent="Gemini Live barge-in interrupt handled (<150ms)",
                    payload={"reason": reason},
                    status="INTERRUPTED",
                )
            ],
            state_snapshot=self.store.snapshot(),
        )

    async def handle_screenshot_triage(
        self,
        image_base64: str,
        mime_type: str,
        prompt: str,
        operator: str = "oncall-lead@enterprise.in",
    ) -> WorkflowResponse:
        from app.vision_triage import analyze_error_screenshot

        session_id = _new_id("VIS")
        extracted, used_gemini = await analyze_error_screenshot(self.gemini, image_base64, mime_type, prompt)
        inc_id = f"INC-VIS-{300 + len(self.store.incidents)}"
        new_inc = {
            "incident_id": inc_id,
            "service": extracted["service"],
            "region": "asia-south1 (Vision Ingested)",
            "severity": extracted["severity"],
            "error_rate_pct": extracted["error_rate_pct"],
            "p99_latency_ms": extracted["p99_latency_ms"],
            "revenue_at_risk_inr_per_min": extracted["revenue_at_risk_inr_per_min"],
            "suspected_commit": extracted["suspected_commit"],
            "sla_breach_in_mins": 8,
            "runbook_id": "RB-UPI-04",
            "recommended_action": extracted["recommended_action"],
            "status": "OPEN",
        }
        self.store.incidents.insert(0, new_inc)
        self.store.deployments[new_inc["service"]] = extracted["suspected_commit"].split(" ")[0]
        self.store.telemetry_series.append(
            {"label": "Vision", "error_pct": new_inc["error_rate_pct"], "p99_ms": new_inc["p99_latency_ms"]}
        )
        self.store.append_audit(
            actor=operator,
            event_type="MULTIMODAL_VISION_INGEST",
            summary=f"Diagnosed screenshot into {inc_id} ({new_inc['service']}) at {new_inc['error_rate_pct']}% errors.",
            metadata={"used_gemini_vision": used_gemini},
        )

        policy = self.guardrail.evaluate("rollback_and_notify", new_inc, self.store.policy_config)
        a2a_trace = [
            A2AMessage(
                id=_new_id("A2A"),
                sender=AgentRole.COMMANDER,
                recipient=AgentRole.TRIAGE,
                intent=f"Gemini Multimodal Vision extracted {inc_id} from screenshot",
                payload=extracted,
            ),
            A2AMessage(
                id=_new_id("A2A"),
                sender=AgentRole.TRIAGE,
                recipient=AgentRole.GUARDRAIL,
                intent=f"Evaluate policy & blast radius for {inc_id}",
                payload=policy.model_dump(),
            ),
        ]

        pending = None
        if policy.requires_hitl:
            approval_id = _new_id("APR")
            planned = [
                f"Execute remediation: {new_inc['recommended_action']}",
                f"Create {new_inc['severity']} Jira incident for {inc_id}",
                "Broadcast Vision RCA summary to Slack #war-room-payments",
            ]
            spoken = (
                f"{extracted['spoken_summary']} Policy Guardrail flagged {policy.risk_tier.value} risk. "
                "Say 'Confirm Approve' or click Confirm & Execute to mitigate."
            )
            pending = PendingApproval(
                approval_id=approval_id,
                incident_id=inc_id,
                action_summary=f"Mitigate {new_inc['service']} + Jira + Slack",
                spoken_prompt=spoken,
                policy=policy,
                planned_actions=planned,
            )
            self.store.pending_approvals[approval_id] = pending
            a2a_trace.append(
                A2AMessage(
                    id=_new_id("A2A"),
                    sender=AgentRole.GUARDRAIL,
                    recipient=AgentRole.COMMANDER,
                    intent="Hold Vision-diagnosed remediation pending Voice HITL confirmation",
                    payload={"approval_id": approval_id},
                    status="AWAITING_HITL",
                )
            )
        else:
            spoken = extracted["spoken_summary"]

        return WorkflowResponse(
            session_id=session_id,
            spoken_reply=spoken,
            detected_language="en-IN",
            used_gemini_api=used_gemini,
            a2a_trace=a2a_trace,
            policy_assessment=policy,
            pending_approval=pending,
            executed_actions=[],
            state_snapshot=self.store.snapshot(),
        )
