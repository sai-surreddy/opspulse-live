/**
 * OpsPulse Live — React-Safe Auto-Fill Script for Hack2skill Idea Submission
 * Paste into Chrome DevTools Console (F12 -> Console) on your open submission page.
 * Does NOT click Submit automatically — review all filled fields before submitting.
 */
(() => {
  const DATA = {
    title: "OpsPulse Live — Voice-Driven Enterprise Incident, Compliance & Multi-System Approval Agent",
    trackKeywords: ["workflow automation", "track 2", "agentic workflow"],
    brief:
      "During P1 enterprise incidents, SLA breaches, or compliance escalations, operations leads lose 25–45 minutes context-switching across 6+ disconnected tools (BigQuery, runbooks, Jira, Slack, PagerDuty, approval emails). OpsPulse Live is a voice-first, governed agentic command center built on Gemini Enterprise, Gemini Live API, and Google Cloud ADK/A2A. Operators speak naturally in English or Hinglish/Hindi with real-time barge-in to triage telemetry, verify blast-radius policies, and execute Voice Human-in-the-Loop approved multi-system workflows (BigQuery -> Policy Guardrail -> Jira + Slack + Rollback + SHA-256 Audit Ledger) in under 90 seconds.",
    problem:
      "Enterprise ops teams face three bottlenecks: (1) Fragmented tooling across BigQuery, runbooks, Jira, and Slack drives 30–45 min MTTR; (2) Naive LLM bots lack deterministic policy guardrails and human sign-off for high-risk production writes; (3) Desk-bound dashboards fail on-call engineers across India who need low-latency, hands-free English + Hinglish voice control.",
    solution:
      "OpsPulse Live orchestrates a 4-agent A2A mesh on Google Cloud ADK fronted by Gemini Live bidirectional audio: (1) Commander Agent handles low-latency voice ingress, mid-sentence barge-in, and English/Hinglish switching; (2) Triage & Knowledge Agent queries BigQuery & Knowledge Catalog runbooks; (3) Compliance & Policy Guardrail Agent scores risk (LOW/MEDIUM/HIGH) via Policy-as-Code and pauses HIGH-risk actions for mandatory Voice HITL confirmation; (4) Workflow Execution Agent atomically updates Jira, Slack, and deployment controllers while sealing every action in a SHA-256 Audit Ledger.",
    techStack:
      "Gemini Live API, Gemini Enterprise, Google Cloud Agent Development Kit (ADK), Agent Designer / Studio, Agent2Agent (A2A) Protocol, Agent Gateway & Sandbox Guardrails, BigQuery, Knowledge Catalog, Cloud Run (FastAPI + WebSockets), Jira & Slack REST APIs, WebAudio / Web Speech Console.",
    usp:
      "1) Policy-Gated Execution (not just voice Q&A): real multi-system writes protected by deterministic blast-radius checks and Voice HITL approval. 2) Live A2A Mesh Visibility + tamper-evident SHA-256 audit trail for SOC2/RBI readiness. 3) Native English & Hinglish code-switching with <150ms barge-in interruption.",
    impact:
      "60%+ reduction in Mean Time to Resolution (40 mins -> <90 seconds), zero unapproved production mutations via Policy-as-Code + Voice HITL, and 100% end-to-end auditability across spoken intent, BigQuery evidence, and downstream system changes."
  };

  function setNativeValue(el, value) {
    const proto = el.tagName === "TEXTAREA"
      ? window.HTMLTextAreaElement.prototype
      : window.HTMLInputElement.prototype;
    const descriptor = Object.getOwnPropertyDescriptor(proto, "value");
    if (descriptor && descriptor.set) {
      descriptor.set.call(el, value);
    } else {
      el.value = value;
    }
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    el.dispatchEvent(new Event("blur", { bubbles: true }));
  }

  function getFieldLabel(el) {
    const parts = [];
    if (el.id) {
      const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lbl) parts.push(lbl.innerText);
    }
    const parentLabel = el.closest("label");
    if (parentLabel) parts.push(parentLabel.innerText);
    const container = el.closest("div, section, fieldset");
    if (container) {
      const heading = container.querySelector("label, h1, h2, h3, h4, p, span");
      if (heading) parts.push(heading.innerText);
    }
    parts.push(el.name || "", el.id || "", el.placeholder || "", el.getAttribute("aria-label") || "");
    return parts.join(" ").toLowerCase();
  }

  const report = [];
  const fields = document.querySelectorAll("input:not([type=hidden]):not([type=file]):not([type=checkbox]):not([type=radio]), textarea, [contenteditable='true']");

  fields.forEach((el) => {
    const hint = getFieldLabel(el);
    let val = null;

    if (/(title|idea name|project name|project title)/.test(hint)) {
      val = DATA.title;
    } else if (/(tech stack|technologies|tools|gemini|architecture)/.test(hint)) {
      val = `${DATA.solution}\n\nTech Stack: ${DATA.techStack}`;
    } else if (/(usp|unique|differentiator)/.test(hint)) {
      val = DATA.usp;
    } else if (/(impact|benefit|business|roi)/.test(hint)) {
      val = DATA.impact;
    } else if (/(problem|challenge|pain)/.test(hint)) {
      val = DATA.problem;
    } else if (/(solution|approach|how it works|proposed)/.test(hint)) {
      val = DATA.solution;
    } else if (/(brief|summary|abstract|description|about|elevator|overview|idea)/.test(hint)) {
      val = DATA.brief;
    }

    if (val) {
      if (el.isContentEditable) {
        el.focus();
        el.innerText = val;
        el.dispatchEvent(new Event("input", { bubbles: true }));
      } else {
        setNativeValue(el, val);
      }
      report.push({ matched: true, tag: el.tagName, hint: hint.slice(0, 70), chars: val.length });
    } else {
      report.push({ matched: false, tag: el.tagName, hint: hint.slice(0, 70), chars: 0 });
    }
  });

  // Try selecting Track 2 in any <select> dropdown
  document.querySelectorAll("select").forEach((sel) => {
    const opt = Array.from(sel.options).find((o) =>
      DATA.trackKeywords.some((kw) => o.text.toLowerCase().includes(kw))
    );
    if (opt) {
      sel.value = opt.value;
      sel.dispatchEvent(new Event("change", { bubbles: true }));
      report.push({ matched: true, tag: "SELECT", hint: opt.text, chars: opt.text.length });
    }
  });

  console.table(report);
  console.log("OpsPulse Live auto-fill complete. Review every field and attach deck/repo links before submitting.");
})();
