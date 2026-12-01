# OpsPulse Live — Sunday Prototype Submission Playbook (Due Dec 6, 2026)

Congratulations **Sai Surreddy** on reaching the prototype stage with **`$100` in Google Cloud credits**! Follow this exact checklist to ship a live Cloud Run deployment, GitHub repo, 90-second demo video, and LinkedIn post before Sunday.

---

## Step 1: Redeem `$100` GCP Credits & Deploy to Cloud Run (~5 Minutes)
1. Redeem your `$100` Google Cloud credit code from the Hack2skill email in Google Cloud Console (`console.cloud.google.com`) and attach it to a billing project (e.g., `opspulse-live-prod`).
2. Push this workspace (`c:\Users\91966\Downloads\hack2skillai`) to a public GitHub repository (`.gitignore` already blocks `.env` and scratch files).
3. Open **Google Cloud Shell** (top-right `>_` icon in Cloud Console) and run:
   ```bash
   git clone <YOUR_GITHUB_REPO_URL>
   cd hack2skillai
   export GEMINI_API_KEY="<YOUR_GEMINI_API_KEY>"
   bash scripts/deploy_cloud_run.sh
   ```
4. *(Optional BigQuery Bonus)* Run [`scripts/setup_bigquery.sql`](scripts/setup_bigquery.sql) in BigQuery Studio (`asia-south1`) and show the live table in your demo!
5. *(Optional Live Slack Bonus)* Set `SLACK_WEBHOOK_URL` in Cloud Run env vars so Slack messages post live during your demo video!

You now have a live HTTPS URL like `https://opspulse-live-xxxxx-el.a.run.app` + live `/.well-known/agent.json` A2A Agent Card!

---

## Step 2: 90-Second Winning Demo Video Script (Record at 1080p)
Use OBS Studio / Loom / Windows `Win+Alt+R`. Keep your deployed **Cloud Run URL** open in Chrome (with TTS Voice Readout checked so judges hear OpsPulse Live speak!).

- **0:00–0:12 — Hook & Problem (12s):**
  > *"Hi, I'm Sai Surreddy, solo builder of OpsPulse Live for Track 2. During a P1 outage, engineers waste 35–45 minutes hopping across BigQuery, runbooks, Jira, Slack, and approvals. OpsPulse Live turns that into a 90-second governed voice workflow powered by Gemini Live, ADK, and A2A."*
- **0:12–0:22 — Show A2A & Cloud Architecture (10s):**
  - Briefly show `/.well-known/agent.json` tab (proving live A2A Agent Card) and switch back to the War-Room Console (`/`).
- **0:22–0:42 — Hinglish Voice Triage + Policy HITL Pause (20s):**
  - Click **Start Live Mic** (or click **Hinglish P1 Command**): *"Arey INC-2048 check karo aur rollback ready karo."*
  - Point out:
    1. Language badge detects `hi-Latn` + sub-second latency.
    2. A2A pipeline highlights **Commander → Triage → Guardrail**.
    3. BigQuery SQL appears in the A2A trace (`14.8%` error rate, `₹48,000/min` at risk).
    4. **Policy Guardrail pauses execution** and shows the amber **Voice HITL Approval Required (HIGH RISK)** card!
- **0:42–0:55 — Barge-In Demo (13s):**
  - While TTS is speaking (or right after), click **Barge-In Interrupt** to demonstrate `<150ms` interruption and audit logging (`BARGE_IN_INTERRUPT`).
- **0:55–1:15 — Voice Confirm & Multi-System Execution (20s):**
  - Speak or click **Voice Confirm Approve** (`"Haan approve kar do"`).
  - Show all 3 enterprise outcomes live:
    1. **BigQuery Incidents tab:** `INC-2048` flips to `MITIGATED` (`14.8% -> 0.4%`, `rel-v4.19.1`).
    2. **Jira Tickets tab:** `OPS-101` created automatically.
    3. **Slack War Room & Audit Ledger tabs:** `#war-room-payments` notified + SHA-256 hash chain updated + header **MTTR Saved: 38.5m**!
- **1:15–1:30 — Closing & Impact (15s):**
  > *"OpsPulse Live cuts MTTR by 60%+, supports English and Hinglish hands-free, and keeps every AI production mutation locked behind deterministic Policy-as-Code and Voice HITL. Thank you!"*

Upload the video to **YouTube (Unlisted or Public)** or **Google Drive (Anyone with link can view)**.

---

## Step 3: Publish LinkedIn Post (10% of Final Judging Score!)
Post a 30-second clip or screenshot of your live War-Room Console on LinkedIn **before submitting**:

```text
Just shipped the live prototype of OpsPulse Live on Google Cloud Run for #BuildWithGemini — Shape What's Next! 🚀

Thank you @GoogleCloudIndia, @Hack2skill & @YourStory for the $100 Google Cloud credits!

As a solo builder in Track 2 (Voice-Driven Agentic Workflow Automation), I tackled a real SRE pain point: cutting 40-minute P1 incident war-room scrambles down to 90 seconds via voice—without sacrificing enterprise safety.

What OpsPulse Live does:
1️⃣ Bidirectional English & Hinglish voice control with <150ms barge-in (Gemini Live API)
2️⃣ Zero-copy BigQuery root-cause triage & A2A Agent Card (/.well-known/agent.json)
3️⃣ Policy-as-Code Guardrail that pauses HIGH-risk rollbacks for mandatory Voice Human-in-the-Loop approval
4️⃣ Atomic Jira ticketing, Slack #war-room updates & tamper-evident SHA-256 Audit Ledger

Check out the live prototype & GitHub repo in the comments!
#BuildWithGemini #GeminiEnterprise #GoogleCloud #AgenticAI #VoiceAI #A2A #ADK
```

---

## Step 4: Final Submission Checklist on Hack2skill
- [ ] Live Cloud Run URL (`https://opspulse-live-...run.app`)
- [ ] Public GitHub Repository URL (with `README.md`, `Dockerfile`, `app/`, `tests/`)
- [ ] 1–2 Minute Demo Video URL (YouTube Unlisted/Public or Drive Public)
- [ ] Updated Pitch Deck PDF (`deck/OpsPulse_Live_Official_Deck.pdf`)
- [ ] LinkedIn Post URL (10% UGC judging pillar!)
