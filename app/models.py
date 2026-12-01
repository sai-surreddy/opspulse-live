"""Pydantic domain models for OpsPulse Live A2A multi-agent workflows."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RiskTier(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class AgentRole(str, Enum):
    COMMANDER = "Commander Agent (Gemini Live)"
    TRIAGE = "Triage & Knowledge Agent (BigQuery)"
    GUARDRAIL = "Compliance & Policy Guardrail Agent"
    EXECUTION = "Workflow Execution Agent (Jira/Slack/Ops)"


class A2AMessage(BaseModel):
    id: str
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    sender: AgentRole
    recipient: AgentRole
    intent: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    status: str = "COMPLETED"


class PolicyAssessment(BaseModel):
    risk_tier: RiskTier
    requires_hitl: bool
    policy_rule: str
    blast_radius: str
    rationale: str


class PendingApproval(BaseModel):
    approval_id: str
    incident_id: str
    action_summary: str
    spoken_prompt: str
    policy: PolicyAssessment
    planned_actions: List[str]
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class AuditEntry(BaseModel):
    seq: int
    timestamp: str
    actor: str
    event_type: str
    summary: str
    evidence_hash: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class VoiceCommandRequest(BaseModel):
    transcript: str
    language_hint: str = "en-IN"
    operator: str = "oncall-lead@enterprise.in"


class ApprovalDecisionRequest(BaseModel):
    approval_id: str
    decision: str  # "approve" | "reject"
    spoken_confirmation: Optional[str] = None
    operator: str = "oncall-lead@enterprise.in"


class BargeInRequest(BaseModel):
    reason: str = "Operator interrupted mid-response"
    new_transcript: Optional[str] = None


class WorkflowResponse(BaseModel):
    session_id: str
    spoken_reply: str
    detected_language: str
    used_gemini_api: bool
    a2a_trace: List[A2AMessage]
    policy_assessment: Optional[PolicyAssessment] = None
    pending_approval: Optional[PendingApproval] = None
    executed_actions: List[str] = Field(default_factory=list)
    state_snapshot: Dict[str, Any] = Field(default_factory=dict)
