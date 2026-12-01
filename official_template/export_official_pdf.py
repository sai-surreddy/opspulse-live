"""Render a pixel-matched 12-slide PDF of the official Hack2skill template via Chrome."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "official_template" / "_media"
RENDERS = ROOT / "official_template" / "_renders"
HTML_OUT = ROOT / "official_template" / "_renders" / "official_deck_print.html"


def main() -> None:
    img1 = (MEDIA / "image1.png").as_uri()
    img2 = (MEDIA / "image2.png").as_uri()
    img3 = (MEDIA / "image3.png").as_uri()
    s5 = (RENDERS / "slide5_process_flow.png").as_uri()
    s6 = (RENDERS / "slide6_wireframe_ui.png").as_uri()
    s7 = (RENDERS / "slide7_architecture.png").as_uri()

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8" />
<style>
  @page {{ size: 10in 5.625in; margin: 0; }}
  * {{ box-sizing: border-box; -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }}
  body {{ margin: 0; font-family: "Google Sans", "Segoe UI", Roboto, sans-serif; color: #0F1016; background: #fff; }}
  .slide {{
    width: 10in; height: 5.625in; position: relative; overflow: hidden;
    background-size: 100% 100%; background-repeat: no-repeat; page-break-after: always;
  }}
  .content {{ position: absolute; left: 0.34in; right: 0.34in; top: 0.78in; bottom: 0.32in; }}
  h1 {{ font-size: 21px; color: #1A73E8; margin: 0 0 12px; font-weight: 700; }}
  h2 {{ font-size: 15px; color: #0F1016; margin: 12px 0 6px; font-weight: 700; }}
  p {{ font-size: 13.5px; line-height: 1.45; margin: 0 0 10px; }}
  ul {{ margin: 4px 0 10px; padding-left: 20px; }}
  li {{ font-size: 13px; line-height: 1.45; margin-bottom: 6px; }}
  .cover-fields {{ position: absolute; left: 0.34in; right: 0.34in; top: 3.55in; font-size: 17px; font-weight: 700; line-height: 2.05; }}
  .diagram {{ width: 100%; max-height: 3.95in; object-fit: contain; display: block; margin: 6px auto 0; }}
</style>
</head>
<body>
  <div class="slide" style="background-image:url('{img1}')">
    <div class="cover-fields">
      <div>Team Name : OpsPulse AI (Solo Participant — OpsPulse Live)</div>
      <div>Team Leader Name : Sai Surreddy</div>
      <div style="color:#1A73E8;">Problem Statement : Track 2 — Voice-Driven Agentic Workflow Automation</div>
    </div>
  </div>

  <div class="slide" style="background-image:url('{img2}')"><div class="content">
    <h1>Brief about the Idea — OpsPulse Live</h1>
    <p>During P1 production outages, vendor SLA breaches, or compliance escalations, engineering and operations leads lose 25–45 minutes context-switching across 6+ disconnected tools (BigQuery metrics, runbooks, Jira, Slack, PagerDuty, and approval threads)—often while away from a desk.</p>
    <p><strong>OpsPulse Live</strong> is a voice-first, policy-governed agentic command center built on <strong>Gemini Enterprise, Gemini Live API, and Google Cloud ADK/A2A</strong>. It compresses a 40-minute war-room scramble into a 90-second hands-free voice workflow:</p>
    <ul>
      <li>Speak naturally in <strong>English or Hinglish/Hindi</strong> with ultra-low-latency mid-sentence barge-in (&lt;150ms).</li>
      <li>Autonomously query <strong>BigQuery</strong> telemetry and <strong>Knowledge Catalog</strong> runbooks to isolate root cause &amp; revenue-at-risk.</li>
      <li>Enforce deterministic <strong>Policy-as-Code</strong> guardrails &amp; mandatory <strong>Voice Human-in-the-Loop (HITL)</strong> sign-off before high-risk mutations.</li>
      <li>Atomically execute production rollbacks, create <strong>Jira</strong> tickets, notify <strong>Slack #war-room</strong>, and seal a <strong>SHA-256 Audit Ledger</strong>.</li>
    </ul>
  </div></div>

  <div class="slide" style="background-image:url('{img2}')"><div class="content">
    <h1>Opportunity, Differentiation &amp; Unique Selling Proposition (USP)</h1>
    <h2>1. How It Solves the Problem (60%+ MTTR Reduction)</h2>
    <ul><li>Eliminates manual cross-tool triage and approval delays (~40 mins &rarr; &lt;90 seconds) by pairing Gemini Live voice ingress with an autonomous 4-agent A2A execution mesh.</li></ul>
    <h2>2. How It Differs From Existing Solutions</h2>
    <ul><li>Existing voice bots stop at read-only Q&amp;A, while naive agent bots lack enterprise safety. OpsPulse Live executes real multi-system mutations gated by deterministic blast-radius rules.</li></ul>
    <h2>3. Core USPs for Indian &amp; Global Enterprises</h2>
    <ul>
      <li><strong>Policy-Gated Voice HITL:</strong> High-risk rollbacks pause and ask for explicit spoken confirmation before execution.</li>
      <li><strong>Live A2A Visibility &amp; Tamper-Evident Audit:</strong> Every spoken intent, BigQuery SQL, and API write is hash-chained (SHA-256) for SOC2/RBI audits.</li>
      <li><strong>Multilingual Hinglish + Barge-In:</strong> Built for on-call Indian SREs and frontline leads responding on the move.</li>
    </ul>
  </div></div>

  <div class="slide" style="background-image:url('{img2}')"><div class="content">
    <h1>Key Features Offered by OpsPulse Live</h1>
    <ul>
      <li><strong>Real-Time Bidirectional Voice &amp; Barge-In:</strong> Gemini Live streaming audio with &lt;150ms mid-sentence interruption and English &harr; Hinglish switching.</li>
      <li><strong>Zero-Copy BigQuery Triage &amp; Runbooks:</strong> Queries live 1-minute error rates, p99 latency, revenue-at-risk, and matches incident runbooks.</li>
      <li><strong>4-Agent A2A Mesh Visualization:</strong> Real-time War-Room UI highlights Commander &rarr; Triage &rarr; Guardrail &rarr; Execution handoffs.</li>
      <li><strong>Deterministic Policy-as-Code Gate:</strong> Classifies LOW/MEDIUM/HIGH risk; auto-runs safe Jira/Slack tickets while pausing HIGH-risk rollbacks.</li>
      <li><strong>Voice Human-in-the-Loop (HITL) Verification:</strong> Operator reviews blast radius and confirms via voice (<em>'Haan Approve' / 'Confirm Approve'</em>) or UI.</li>
      <li><strong>Atomic Multi-System Actions &amp; SHA-256 Ledger:</strong> Updates deployment version, creates Jira ticket, posts Slack #war-room alert, and logs audit hashes.</li>
    </ul>
  </div></div>

  <div class="slide" style="background-image:url('{img2}')"><div class="content">
    <h1>Process Flow &amp; Use-Case Diagram (Voice Ingress &rarr; A2A Mesh &rarr; HITL &rarr; Execution)</h1>
    <img class="diagram" src="{s5}" />
  </div></div>

  <div class="slide" style="background-image:url('{img2}')"><div class="content">
    <h1>Working Prototype UI: OpsPulse Live War-Room Voice Console</h1>
    <img class="diagram" src="{s6}" />
  </div></div>

  <div class="slide" style="background-image:url('{img2}')"><div class="content">
    <h1>System Architecture: Gemini Enterprise, Gemini Live API, ADK &amp; A2A</h1>
    <img class="diagram" src="{s7}" />
  </div></div>

  <div class="slide" style="background-image:url('{img2}')"><div class="content">
    <h1>Technologies Used in OpsPulse Live</h1>
    <h2>Voice &amp; Foundation AI</h2>
    <ul><li>Google Gemini Live API (real-time bidirectional audio, barge-in, multilingual switching, function calling) &amp; Gemini Enterprise models.</li></ul>
    <h2>Agent Orchestration &amp; Enterprise Governance</h2>
    <ul><li>Google Cloud Agent Development Kit (ADK), Agent Designer / Studio, Agent2Agent (A2A) Protocol, Agent Gateway &amp; Sandbox Guardrails.</li></ul>
    <h2>Google Cloud Data &amp; Runtime Stack</h2>
    <ul><li>Google Cloud Run (Python FastAPI + WebSockets), BigQuery (1m telemetry), Knowledge Catalog (runbooks), Cloud SQL / Firestore (Audit Ledger).</li></ul>
    <h2>Enterprise Connectors &amp; Frontend Console</h2>
    <ul><li>Jira / ServiceNow REST APIs, Slack / MS Teams Webhooks, PagerDuty API, WebAudio / Web Speech API War-Room UI.</li></ul>
  </div></div>

  <div class="slide" style="background-image:url('{img2}')"><div class="content">
    <h1>How OpsPulse Live Uses Gemini Enterprise &amp; Agent Architecture</h1>
    <ul>
      <li><strong>1. Gemini Live Multimodal Voice Ingress:</strong> Streams low-latency audio, supports mid-sentence barge-in, and triggers live tool calls in English or Hinglish.</li>
      <li><strong>2. Agent Designer &amp; ADK Orchestration:</strong> Defines deterministic agent roles &amp; tool schemas so regulated enterprise steps follow auditable paths.</li>
    </ul>
    <h2>3. Agent2Agent (A2A) Multi-Agent Collaboration</h2>
    <ul>
      <li><strong>Commander Agent</strong> parses spoken intent and delegates via A2A to the Triage &amp; Knowledge Agent.</li>
      <li><strong>Triage Agent</strong> grounds responses in zero-copy BigQuery &amp; Knowledge Catalog data (no ungrounded guessing).</li>
      <li><strong>Compliance &amp; Policy Guardrail Agent</strong> enforces Agent Gateway/Sandbox rules and pauses HIGH-risk writes for Voice HITL.</li>
      <li><strong>Workflow Execution Agent</strong> runs approved Jira, Slack, and rollback actions while sealing SHA-256 audit hashes.</li>
    </ul>
  </div></div>

  <div class="slide" style="background-image:url('{img2}')"><div class="content">
    <h1>Estimated Implementation Cost (Hackathon MVP &amp; Production)</h1>
    <h2>Hackathon Prototype Phase (Covered by $100 Google Cloud Credits): ~$18–$30 total</h2>
    <ul>
      <li>Gemini Live / Gemini API tokens &amp; audio minutes for testing &amp; demo: ~$10–$15</li>
      <li>Google Cloud Run (serverless FastAPI + WebSocket backend, scale-to-zero): ~$3–$5</li>
      <li>BigQuery sandbox telemetry queries (&lt;1 TB free tier) &amp; Firestore Audit Ledger: ~$2–$5</li>
    </ul>
    <h2>Production Enterprise Unit Economics (Per 1,000 Incidents Resolved)</h2>
    <ul>
      <li>Estimated AI + Cloud cost: ~$0.06–$0.12 per 90-second voice-resolved incident vs. ~40 mins of engineering war-room cost.</li>
      <li>ROI Break-Even: Saving even one P1 checkout/UPI outage minute (INR 48,000/min) pays for years of platform runtime.</li>
    </ul>
  </div></div>

  <div class="slide" style="background-image:url('{img2}')"><div class="content">
    <h1>Solo Execution Plan, Governance &amp; Hackathon Deliverables</h1>
    <h2>1. Current Working Progress (Ready at Idea Stage)</h2>
    <ul><li>Core FastAPI + WebSocket A2A orchestrator, Policy Guardrail engine, War-Room UI, and automated unit tests are already built and passing.</li></ul>
    <h2>2. 6-Day Prototype Plan with $100 GCP Credits</h2>
    <ul>
      <li><strong>Days 1–2:</strong> Deploy OpsPulse Live to Cloud Run with live Gemini Live bidirectional WebSocket audio.</li>
      <li><strong>Days 3–4:</strong> Connect live BigQuery incident tables, Secret Manager, and Jira/Slack sandbox webhooks.</li>
      <li><strong>Days 5–6:</strong> Record 90-second live demo video (Hinglish voice &rarr; Policy pause &rarr; Barge-in/Confirm &rarr; Jira/Slack/Rollback) &amp; share LinkedIn build journey (#BuildWithGemini).</li>
    </ul>
  </div></div>

  <div class="slide" style="background-image:url('{img3}')"></div>
</body>
</html>
"""
    HTML_OUT.write_text(html, encoding="utf-8")
    print("WROTE:", HTML_OUT)


if __name__ == "__main__":
    main()
