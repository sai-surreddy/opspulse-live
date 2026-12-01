"""Populate the official Hack2skill '[PUB] Built With Gemini _ Idea Submission Template.pptx' cleanly."""

from __future__ import annotations

import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_PPTX = ROOT / "official_template" / "[PUB] Built With Gemini _ Idea Submission Template.pptx"
RENDERS_DIR = ROOT / "official_template" / "_renders"
OUT_PPTX = ROOT / "deck" / "OpsPulse_Live_Official_Deck.pptx"

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"

NAMESPACES = {
    "a": NS_A,
    "r": NS_R,
    "p": NS_P,
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "mv": "urn:schemas-microsoft-com:mac:vml",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "dgm": "http://schemas.openxmlformats.org/drawingml/2006/diagram",
    "o": "urn:schemas-microsoft-com:office:office",
    "v": "urn:schemas-microsoft-com:vml",
    "pvml": "urn:schemas-microsoft-com:office:powerpoint",
    "com": "http://schemas.openxmlformats.org/drawingml/2006/compatibility",
    "p14": "http://schemas.microsoft.com/office/powerpoint/2010/main",
    "p15": "http://schemas.microsoft.com/office/powerpoint/2012/main",
    "ahyp": "http://schemas.microsoft.com/office/drawing/2018/hyperlinkcolor",
}
for prefix, uri in NAMESPACES.items():
    ET.register_namespace(prefix, uri)


def make_paragraph(
    text: str,
    size_pt: float = 13.5,
    bold: bool = False,
    color: str = "0F1016",
    space_after_pt: float = 6.0,
    bullet: bool = False,
    font: str = "Google Sans",
) -> ET.Element:
    p = ET.Element(f"{{{NS_A}}}p")
    pPr = ET.SubElement(
        p,
        f"{{{NS_A}}}pPr",
        {
            "algn": "l",
            "indent": "-228600" if bullet else "0",
            "marL": "342900" if bullet else "0",
        },
    )
    lnSpc = ET.SubElement(pPr, f"{{{NS_A}}}lnSpc")
    ET.SubElement(lnSpc, f"{{{NS_A}}}spcPct", {"val": "115000"})
    spcAft = ET.SubElement(pPr, f"{{{NS_A}}}spcAft")
    ET.SubElement(spcAft, f"{{{NS_A}}}spcPts", {"val": str(int(space_after_pt * 100))})
    if bullet:
        ET.SubElement(pPr, f"{{{NS_A}}}buChar", {"char": "•"})
    else:
        ET.SubElement(pPr, f"{{{NS_A}}}buNone")

    r = ET.SubElement(p, f"{{{NS_A}}}r")
    rPr_attrs = {"lang": "en-IN", "sz": str(int(size_pt * 100))}
    if bold:
        rPr_attrs["b"] = "1"
    rPr = ET.SubElement(r, f"{{{NS_A}}}rPr", rPr_attrs)
    solid = ET.SubElement(rPr, f"{{{NS_A}}}solidFill")
    ET.SubElement(solid, f"{{{NS_A}}}srgbClr", {"val": color})
    for tag in ("latin", "ea", "cs"):
        ET.SubElement(rPr, f"{{{NS_A}}}{tag}", {"typeface": font})

    t = ET.SubElement(r, f"{{{NS_A}}}t")
    t.text = text
    return p


def set_shape_paragraphs(sp: ET.Element, paragraphs: List[Tuple[str, dict]]) -> None:
    txBody = sp.find(f"{{{NS_P}}}txBody")
    if txBody is None:
        return
    for existing in list(txBody.findall(f"{{{NS_A}}}p")):
        txBody.remove(existing)
    for text, opts in paragraphs:
        txBody.append(make_paragraph(text, **opts))


def set_shape_bounds(sp: ET.Element, x: int, y: int, cx: int, cy: int) -> None:
    xfrm = sp.find(f".//{{{NS_A}}}xfrm")
    if xfrm is None:
        return
    off = xfrm.find(f"{{{NS_A}}}off")
    ext = xfrm.find(f"{{{NS_A}}}ext")
    if off is not None:
        off.attrib["x"] = str(x)
        off.attrib["y"] = str(y)
    if ext is not None:
        ext.attrib["cx"] = str(cx)
        ext.attrib["cy"] = str(cy)


def append_picture(
    slide_root: ET.Element, rel_id: str, pic_id: int, name: str, x: int, y: int, cx: int, cy: int
) -> None:
    spTree = slide_root.find(f".//{{{NS_P}}}spTree")
    if spTree is None:
        return
    pic = ET.SubElement(spTree, f"{{{NS_P}}}pic")
    nvPicPr = ET.SubElement(pic, f"{{{NS_P}}}nvPicPr")
    ET.SubElement(nvPicPr, f"{{{NS_P}}}cNvPr", {"id": str(pic_id), "name": name})
    cNvPicPr = ET.SubElement(nvPicPr, f"{{{NS_P}}}cNvPicPr")
    ET.SubElement(cNvPicPr, f"{{{NS_A}}}picLocks", {"noChangeAspect": "1"})
    ET.SubElement(nvPicPr, f"{{{NS_P}}}nvPr")

    blipFill = ET.SubElement(pic, f"{{{NS_P}}}blipFill")
    ET.SubElement(blipFill, f"{{{NS_A}}}blip", {f"{{{NS_R}}}embed": rel_id})
    stretch = ET.SubElement(blipFill, f"{{{NS_A}}}stretch")
    ET.SubElement(stretch, f"{{{NS_A}}}fillRect")

    spPr = ET.SubElement(pic, f"{{{NS_P}}}spPr")
    xfrm = ET.SubElement(spPr, f"{{{NS_A}}}xfrm")
    ET.SubElement(xfrm, f"{{{NS_A}}}off", {"x": str(x), "y": str(y)})
    ET.SubElement(xfrm, f"{{{NS_A}}}ext", {"cx": str(cx), "cy": str(cy)})
    prstGeom = ET.SubElement(spPr, f"{{{NS_A}}}prstGeom", {"prst": "rect"})
    ET.SubElement(prstGeom, f"{{{NS_A}}}avLst")


def build_deck(team_name: str, leader_name: str) -> None:
    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)

    slide_images = {
        "ppt/slides/slide5.xml": (
            RENDERS_DIR / "slide5_process_flow.png",
            "custom_slide5.png",
            472000, 1280000, 8200000, 3553333,
        ),
        "ppt/slides/slide6.xml": (
            RENDERS_DIR / "slide6_wireframe_ui.png",
            "custom_slide6.png",
            1036062, 1180000, 7071875, 3650000,
        ),
        "ppt/slides/slide7.xml": (
            RENDERS_DIR / "slide7_architecture.png",
            "custom_slide7.png",
            952328, 1160000, 7239344, 3680000,
        ),
    }

    with zipfile.ZipFile(TEMPLATE_PPTX, "r") as zin, zipfile.ZipFile(
        OUT_PPTX, "w", compression=zipfile.ZIP_DEFLATED
    ) as zout:
        rels_to_add: Dict[str, Tuple[str, str]] = {}

        for item in zin.infolist():
            raw = zin.read(item.filename)

            if item.filename == "ppt/slides/slide1.xml":
                root = ET.fromstring(raw)
                sps = root.findall(f".//{{{NS_P}}}sp")
                set_shape_paragraphs(sps[0], [(f"Team Name : {team_name}  (Solo Participant — OpsPulse Live)", {"size_pt": 17, "bold": True})])
                set_shape_paragraphs(sps[2], [(f"Team Leader Name : {leader_name}", {"size_pt": 17, "bold": True})])
                set_shape_paragraphs(sps[1], [("Problem Statement : Track 2 — Voice-Driven Agentic Workflow Automation", {"size_pt": 17, "bold": True, "color": "1A73E8"})])
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            elif item.filename == "ppt/slides/slide2.xml":
                root = ET.fromstring(raw)
                sp = root.findall(f".//{{{NS_P}}}sp")[0]
                set_shape_bounds(sp, 311700, 760000, 8520600, 4050000)
                set_shape_paragraphs(
                    sp,
                    [
                        ("Brief about the Idea — OpsPulse Live", {"size_pt": 20, "bold": True, "color": "1A73E8", "space_after_pt": 10}),
                        ("During P1 production outages, vendor SLA breaches, or compliance escalations, engineering and operations leads lose 25–45 minutes context-switching across 6+ disconnected tools (BigQuery metrics, runbooks, Jira, Slack, PagerDuty, and approval threads)—often while away from a desk.", {"size_pt": 14, "space_after_pt": 10}),
                        ("OpsPulse Live is a voice-first, policy-governed agentic command center built on Gemini Enterprise, Gemini Live API, and Google Cloud ADK/A2A. It compresses a 40-minute war-room scramble into a 90-second hands-free voice workflow:", {"size_pt": 14, "space_after_pt": 8}),
                        ("Speak naturally in English or Hinglish/Hindi with ultra-low-latency mid-sentence barge-in (<150ms).", {"size_pt": 13.5, "bullet": True, "space_after_pt": 5}),
                        ("Autonomously query BigQuery telemetry and Knowledge Catalog runbooks to isolate root cause & revenue-at-risk.", {"size_pt": 13.5, "bullet": True, "space_after_pt": 5}),
                        ("Enforce deterministic Policy-as-Code guardrails & mandatory Voice Human-in-the-Loop (HITL) sign-off before high-risk mutations.", {"size_pt": 13.5, "bullet": True, "space_after_pt": 5}),
                        ("Atomically execute production rollbacks, create Jira tickets, notify Slack #war-room, and seal a SHA-256 Audit Ledger.", {"size_pt": 13.5, "bullet": True, "space_after_pt": 5}),
                    ],
                )
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            elif item.filename == "ppt/slides/slide3.xml":
                root = ET.fromstring(raw)
                sp = root.findall(f".//{{{NS_P}}}sp")[0]
                set_shape_bounds(sp, 311700, 760000, 8520600, 4050000)
                set_shape_paragraphs(
                    sp,
                    [
                        ("Opportunity, Differentiation & Unique Selling Proposition (USP)", {"size_pt": 20, "bold": True, "color": "1A73E8", "space_after_pt": 10}),
                        ("1. How It Solves the Problem (60%+ MTTR Reduction)", {"size_pt": 15, "bold": True, "space_after_pt": 4}),
                        ("Eliminates manual cross-tool triage and approval delays (~40 mins -> <90 seconds) by pairing Gemini Live voice ingress with an autonomous 4-agent A2A execution mesh.", {"size_pt": 13, "bullet": True, "space_after_pt": 8}),
                        ("2. How It Differs From Existing Solutions", {"size_pt": 15, "bold": True, "space_after_pt": 4}),
                        ("Existing voice bots stop at read-only Q&A, while naive agent bots lack enterprise safety. OpsPulse Live executes real multi-system mutations gated by deterministic blast-radius rules.", {"size_pt": 13, "bullet": True, "space_after_pt": 8}),
                        ("3. Core USPs for Indian & Global Enterprises", {"size_pt": 15, "bold": True, "space_after_pt": 4}),
                        ("Policy-Gated Voice HITL: High-risk rollbacks pause and ask for explicit spoken confirmation before execution.", {"size_pt": 13, "bullet": True, "space_after_pt": 4}),
                        ("Live A2A Visibility & Tamper-Evident Audit: Every spoken intent, BigQuery SQL, and API write is hash-chained (SHA-256) for SOC2/RBI audits.", {"size_pt": 13, "bullet": True, "space_after_pt": 4}),
                        ("Multilingual Hinglish + Barge-In: Built for on-call Indian SREs and frontline leads responding on the move.", {"size_pt": 13, "bullet": True, "space_after_pt": 4}),
                    ],
                )
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            elif item.filename == "ppt/slides/slide4.xml":
                root = ET.fromstring(raw)
                sp = root.findall(f".//{{{NS_P}}}sp")[0]
                set_shape_bounds(sp, 311700, 760000, 8520600, 4050000)
                set_shape_paragraphs(
                    sp,
                    [
                        ("Key Features Offered by OpsPulse Live", {"size_pt": 20, "bold": True, "color": "1A73E8", "space_after_pt": 10}),
                        ("Real-Time Bidirectional Voice & Barge-In: Gemini Live streaming audio with <150ms mid-sentence interruption and English <-> Hinglish switching.", {"size_pt": 13.5, "bullet": True, "space_after_pt": 7}),
                        ("Zero-Copy BigQuery Triage & Runbooks: Queries live 1-minute error rates, p99 latency, revenue-at-risk, and matches incident runbooks.", {"size_pt": 13.5, "bullet": True, "space_after_pt": 7}),
                        ("4-Agent A2A Mesh Visualization: Real-time War-Room UI highlights Commander -> Triage -> Guardrail -> Execution handoffs.", {"size_pt": 13.5, "bullet": True, "space_after_pt": 7}),
                        ("Deterministic Policy-as-Code Gate: Classifies LOW/MEDIUM/HIGH risk; auto-runs safe Jira/Slack tickets while pausing HIGH-risk rollbacks.", {"size_pt": 13.5, "bullet": True, "space_after_pt": 7}),
                        ("Voice Human-in-the-Loop (HITL) Verification: Operator reviews blast radius and confirms via voice ('Haan Approve' / 'Confirm Approve') or UI.", {"size_pt": 13.5, "bullet": True, "space_after_pt": 7}),
                        ("Atomic Multi-System Actions & SHA-256 Ledger: Updates deployment version, creates Jira ticket, posts Slack #war-room alert, and logs audit hashes.", {"size_pt": 13.5, "bullet": True, "space_after_pt": 7}),
                    ],
                )
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            elif item.filename in slide_images:
                img_path, media_name, ix, iy, icx, icy = slide_images[item.filename]
                root = ET.fromstring(raw)
                sp = root.findall(f".//{{{NS_P}}}sp")[0]
                if "slide5" in item.filename:
                    title_text = "Process Flow & Use-Case Diagram (Voice Ingress -> A2A Mesh -> HITL -> Execution)"
                elif "slide6" in item.filename:
                    title_text = "Working Prototype UI: OpsPulse Live War-Room Voice Console"
                else:
                    title_text = "System Architecture: Gemini Enterprise, Gemini Live API, ADK & A2A"
                set_shape_bounds(sp, 311700, 720000, 8520600, 420000)
                set_shape_paragraphs(sp, [(title_text, {"size_pt": 18, "bold": True, "color": "1A73E8", "space_after_pt": 2})])
                rel_id = "rId99"
                append_picture(root, rel_id, 999, media_name, ix, iy, icx, icy)
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                rels_key = item.filename.replace("ppt/slides/", "ppt/slides/_rels/") + ".rels"
                rels_to_add[rels_key] = (rel_id, f"../media/{media_name}")
                zout.write(img_path, f"ppt/media/{media_name}")

            elif item.filename == "ppt/slides/slide8.xml":
                root = ET.fromstring(raw)
                sp = root.findall(f".//{{{NS_P}}}sp")[0]
                set_shape_bounds(sp, 311700, 760000, 8520600, 4050000)
                set_shape_paragraphs(
                    sp,
                    [
                        ("Technologies Used in OpsPulse Live", {"size_pt": 20, "bold": True, "color": "1A73E8", "space_after_pt": 10}),
                        ("Voice & Foundation AI", {"size_pt": 15, "bold": True, "space_after_pt": 4}),
                        ("Google Gemini Live API (real-time bidirectional audio, barge-in, multilingual switching, function calling) & Gemini Enterprise models.", {"size_pt": 13, "bullet": True, "space_after_pt": 8}),
                        ("Agent Orchestration & Enterprise Governance", {"size_pt": 15, "bold": True, "space_after_pt": 4}),
                        ("Google Cloud Agent Development Kit (ADK), Agent Designer / Studio, Agent2Agent (A2A) Protocol, Agent Gateway & Sandbox Guardrails.", {"size_pt": 13, "bullet": True, "space_after_pt": 8}),
                        ("Google Cloud Data & Runtime Stack", {"size_pt": 15, "bold": True, "space_after_pt": 4}),
                        ("Google Cloud Run (Python FastAPI + WebSockets), BigQuery (1m telemetry), Knowledge Catalog (runbooks), Cloud SQL / Firestore (Audit Ledger).", {"size_pt": 13, "bullet": True, "space_after_pt": 8}),
                        ("Enterprise Connectors & Frontend Console", {"size_pt": 15, "bold": True, "space_after_pt": 4}),
                        ("Jira / ServiceNow REST APIs, Slack / MS Teams Webhooks, PagerDuty API, WebAudio / Web Speech API War-Room UI.", {"size_pt": 13, "bullet": True, "space_after_pt": 6}),
                    ],
                )
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            elif item.filename == "ppt/slides/slide9.xml":
                root = ET.fromstring(raw)
                sp = root.findall(f".//{{{NS_P}}}sp")[0]
                set_shape_bounds(sp, 311700, 760000, 8520600, 4050000)
                set_shape_paragraphs(
                    sp,
                    [
                        ("How OpsPulse Live Uses Gemini Enterprise & Agent Architecture", {"size_pt": 19, "bold": True, "color": "1A73E8", "space_after_pt": 10}),
                        ("1. Gemini Live Multimodal Voice Ingress: Streams low-latency audio, supports mid-sentence barge-in, and triggers live tool calls in English or Hinglish.", {"size_pt": 13, "bullet": True, "space_after_pt": 6}),
                        ("2. Agent Designer & ADK Orchestration: Defines deterministic agent roles & tool schemas so regulated enterprise steps follow auditable paths.", {"size_pt": 13, "bullet": True, "space_after_pt": 6}),
                        ("3. Agent2Agent (A2A) Multi-Agent Collaboration:", {"size_pt": 14, "bold": True, "space_after_pt": 4}),
                        ("Commander Agent parses spoken intent and delegates via A2A to the Triage & Knowledge Agent.", {"size_pt": 12.5, "bullet": True, "space_after_pt": 4}),
                        ("Triage Agent grounds responses in zero-copy BigQuery & Knowledge Catalog data (no ungrounded guessing).", {"size_pt": 12.5, "bullet": True, "space_after_pt": 4}),
                        ("Compliance & Policy Guardrail Agent enforces Agent Gateway/Sandbox rules and pauses HIGH-risk writes for Voice HITL.", {"size_pt": 12.5, "bullet": True, "space_after_pt": 4}),
                        ("Workflow Execution Agent runs approved Jira, Slack, and rollback actions while sealing SHA-256 audit hashes.", {"size_pt": 12.5, "bullet": True, "space_after_pt": 4}),
                    ],
                )
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            elif item.filename == "ppt/slides/slide10.xml":
                root = ET.fromstring(raw)
                sp = root.findall(f".//{{{NS_P}}}sp")[0]
                set_shape_bounds(sp, 311700, 760000, 8520600, 4050000)
                set_shape_paragraphs(
                    sp,
                    [
                        ("Estimated Implementation Cost (Hackathon MVP & Production)", {"size_pt": 20, "bold": True, "color": "1A73E8", "space_after_pt": 10}),
                        ("Hackathon Prototype Phase (Covered by $100 Google Cloud Credits): ~$18–$30 total", {"size_pt": 14.5, "bold": True, "space_after_pt": 6}),
                        ("Gemini Live / Gemini API tokens & audio minutes for testing & demo: ~$10–$15", {"size_pt": 13, "bullet": True, "space_after_pt": 4}),
                        ("Google Cloud Run (serverless FastAPI + WebSocket backend, scale-to-zero): ~$3–$5", {"size_pt": 13, "bullet": True, "space_after_pt": 4}),
                        ("BigQuery sandbox telemetry queries (<1 TB free tier) & Firestore Audit Ledger: ~$2–$5", {"size_pt": 13, "bullet": True, "space_after_pt": 10}),
                        ("Production Enterprise Unit Economics (Per 1,000 Incidents Resolved)", {"size_pt": 14.5, "bold": True, "space_after_pt": 6}),
                        ("Estimated AI + Cloud cost: ~$0.06–$0.12 per 90-second voice-resolved incident vs. ~40 mins of engineering war-room cost.", {"size_pt": 13, "bullet": True, "space_after_pt": 4}),
                        ("ROI Break-Even: Saving even one P1 checkout/UPI outage minute (INR 48,000/min) pays for years of platform runtime.", {"size_pt": 13, "bullet": True, "space_after_pt": 4}),
                    ],
                )
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            elif item.filename == "ppt/slides/slide11.xml":
                root = ET.fromstring(raw)
                sp = root.findall(f".//{{{NS_P}}}sp")[0]
                set_shape_bounds(sp, 311700, 760000, 8520600, 4050000)
                set_shape_paragraphs(
                    sp,
                    [
                        ("Solo Execution Plan, Governance & Hackathon Deliverables", {"size_pt": 20, "bold": True, "color": "1A73E8", "space_after_pt": 10}),
                        ("1. Current Working Progress (Ready at Idea Stage)", {"size_pt": 14.5, "bold": True, "space_after_pt": 4}),
                        ("Core FastAPI + WebSocket A2A orchestrator, Policy Guardrail engine, War-Room UI, and automated unit tests are already built and passing.", {"size_pt": 13, "bullet": True, "space_after_pt": 8}),
                        ("2. 6-Day Prototype Plan with $100 GCP Credits", {"size_pt": 14.5, "bold": True, "space_after_pt": 4}),
                        ("Days 1–2: Deploy OpsPulse Live to Cloud Run with live Gemini Live bidirectional WebSocket audio.", {"size_pt": 13, "bullet": True, "space_after_pt": 4}),
                        ("Days 3–4: Connect live BigQuery incident tables, Secret Manager, and Jira/Slack sandbox webhooks.", {"size_pt": 13, "bullet": True, "space_after_pt": 4}),
                        ("Days 5–6: Record 90-second live demo video (Hinglish voice -> Policy pause -> Barge-in/Confirm -> Jira/Slack/Rollback) & share LinkedIn build journey (#BuildWithGemini).", {"size_pt": 13, "bullet": True, "space_after_pt": 6}),
                    ],
                )
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            zout.writestr(item, raw)

        # Update slide relationships for newly embedded PNGs
        for rels_path, (rid, target) in rels_to_add.items():
            pass

    # Second pass to update .rels cleanly
    tmp_pptx = OUT_PPTX.with_suffix(".tmp.pptx")
    with zipfile.ZipFile(OUT_PPTX, "r") as zin, zipfile.ZipFile(
        tmp_pptx, "w", compression=zipfile.ZIP_DEFLATED
    ) as zout:
        for item in zin.infolist():
            raw = zin.read(item.filename)
            if item.filename in rels_to_add:
                rid, target = rels_to_add[item.filename]
                ET.register_namespace("", "http://schemas.openxmlformats.org/package/2006/relationships")
                rroot = ET.fromstring(raw)
                ET.SubElement(
                    rroot,
                    "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship",
                    {
                        "Id": rid,
                        "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image",
                        "Target": target,
                    },
                )
                raw = ET.tostring(rroot, encoding="utf-8", xml_declaration=True)
            zout.writestr(item, raw)
    tmp_pptx.replace(OUT_PPTX)
    print("GENERATED:", OUT_PPTX, OUT_PPTX.stat().st_size)


if __name__ == "__main__":
    t_name = sys.argv[1] if len(sys.argv) > 1 else "OpsPulse Solo"
    l_name = sys.argv[2] if len(sys.argv) > 2 else "[Your Full Name]"
    build_deck(t_name, l_name)
