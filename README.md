# OpsPulse Live

**Track 2 — Voice-Driven Agentic Workflow Automation (`Build with Gemini: Shape What's Next`)**

**OpsPulse Live** is a voice-first, policy-governed enterprise incident, compliance, and multi-system workflow agent built for **Gemini Enterprise**, **Gemini Live API**, **Google Cloud ADK**, and **Agent2Agent (A2A)** orchestration.

---

## Architecture

```mermaid
flowchart LR
    U["Operator Voice (EN / Hinglish)"] -->|"Gemini Live + Barge-In"| C["Commander Agent"]
    C -->|"A2A"| T["Triage & Knowledge Agent (BigQuery)"]
    T -->|"A2A"| G["Policy & Blast-Radius Guardrail"]
    G -->|"HIGH Risk: Voice HITL Pause"| U
    G -->|"Approved / Low-Med Risk"| E["Workflow Execution Agent"]
    E --> J["Jira / ServiceNow"]
    E --> S["Slack #war-room"]
    E --> D["Production Rollback"]
    E --> A["SHA-256 Audit Ledger"]
```

---

## Key Prototype Capabilities
- **Gemini Live API Bridge (`/ws/gemini-live`):** Bidirectional `BidiGenerateContent` WebSocket relay with tool declarations (`run_opspulse_workflow`, `verify_voice_approval`) and `<150ms` barge-in.
- **Standard A2A Agent Card (`/.well-known/agent.json` & `/api/a2a/agents`):** Publishes `A2A/1.0` capabilities, 4 specialist agents, and skills.
- **Policy-as-Code & Voice HITL Gate:** Deterministic risk scoring (`LOW`/`MEDIUM`/`HIGH`) pauses destructive production rollbacks for explicit spoken/UI confirmation.
- **Google Cloud & SaaS Connectors:** Optional live Slack webhook notifications (`SLACK_WEBHOOK_URL`), Firestore Audit Ledger (`ENABLE_FIRESTORE=1`), and BigQuery dataset schema ([`scripts/setup_bigquery.sql`](scripts/setup_bigquery.sql)).

---

## Quickstart (Local)

```powershell
# Optional: enable live Gemini API reasoning & Gemini Live WebSocket
# $env:GEMINI_API_KEY="your-key"

python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open:
- **War-Room Voice Console:** `http://127.0.0.1:8000/`
- **A2A Agent Card:** `http://127.0.0.1:8000/.well-known/agent.json`
- **8-Slide Pitch Deck:** `http://127.0.0.1:8000/pitch`

---

## Deploy to Google Cloud Run (`$100` GCP Credits)

In Google Cloud Shell:

```bash
export GEMINI_API_KEY="your-gemini-api-key"
bash scripts/deploy_cloud_run.sh
```

---

## Running Verification Tests

```powershell
python -m unittest discover -s tests -v
```

---

## Submission & Demo Assets
- Prototype launch & 90s demo video script: [`PROTOTYPE_PLAYBOOK.md`](PROTOTYPE_PLAYBOOK.md)
- Official 12-slide template deck (PDF): [`deck/OpsPulse_Live_Official_Deck.pdf`](deck/OpsPulse_Live_Official_Deck.pdf)
- Submission copy & LinkedIn post: [`SUBMISSION_COPY.md`](SUBMISSION_COPY.md)
