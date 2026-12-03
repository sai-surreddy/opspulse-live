"""Verification tests for OpsPulse Live A2A workflow, HITL gating, Hinglish, and barge-in."""

import json
import os
import unittest

os.environ["OPSPULSE_OFFLINE"] = "1"

from app.main import (
    a2a_agent_card,
    analyze_screenshot,
    approve,
    barge_in,
    demo_target_checkout,
    get_connectors,
    health,
    index,
    inject_target_chaos,
    orchestrator,
    pitch_deck,
    probe_target_service,
    store,
    text_to_speech,
    update_policy_config,
    voice_command,
)
from app.models import (
    ApprovalDecisionRequest,
    BargeInRequest,
    PolicyConfigUpdateRequest,
    ScreenshotAnalysisRequest,
    TtsRequest,
    VoiceCommandRequest,
)


def _run_coro(coro):
    """Drive an async coroutine without creating an OS loopback socketpair."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


class OpsPulseWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        store.reset()
        orchestrator.gemini.api_key = ""

    def test_p1_rollback_requires_hitl_then_executes_on_voice_confirm(self) -> None:
        res1 = _run_coro(
            voice_command(VoiceCommandRequest(transcript="Investigate INC-2048 and prepare production rollback"))
        )
        data1 = json.loads(res1.body.decode("utf-8"))
        self.assertIsNotNone(data1["pending_approval"])
        self.assertEqual(data1["policy_assessment"]["risk_tier"], "HIGH")
        self.assertEqual(len(data1["executed_actions"]), 0)

        res2 = _run_coro(voice_command(VoiceCommandRequest(transcript="Haan approve kar do")))
        data2 = json.loads(res2.body.decode("utf-8"))
        self.assertIsNone(data2["pending_approval"])
        self.assertGreaterEqual(len(data2["executed_actions"]), 3)
        self.assertEqual(data2["state_snapshot"]["incidents"][0]["status"], "MITIGATED")
        self.assertEqual(len(data2["state_snapshot"]["jira_tickets"]), 1)
        self.assertEqual(data2["state_snapshot"]["telemetry_series"][-1]["error_pct"], 0.4)
        self.assertIn("bigquery_rows", data1["a2a_trace"][0]["payload"])
        self.assertIn("bigquery_source", data1["a2a_trace"][0]["payload"])

    def test_qa_followup_uses_runbook_and_telemetry(self) -> None:
        res = _run_coro(
            voice_command(
                VoiceCommandRequest(transcript="Why did upi-checkout-gateway fail and what are the runbook steps?")
            )
        )
        data = json.loads(res.body.decode("utf-8"))
        self.assertEqual(data["policy_assessment"]["risk_tier"], "LOW")
        self.assertIsNone(data["pending_approval"])
        self.assertIn("Redis", data["spoken_reply"])
        self.assertIn("RB-UPI-04", data["spoken_reply"])

    def test_medium_risk_ticket_executes_without_hitl(self) -> None:
        res = _run_coro(
            voice_command(VoiceCommandRequest(transcript="Create Jira ticket for INC-2049 GST invoice lag"))
        )
        data = json.loads(res.body.decode("utf-8"))
        self.assertEqual(data["policy_assessment"]["risk_tier"], "MEDIUM")
        self.assertIsNone(data["pending_approval"])
        self.assertGreaterEqual(len(data["executed_actions"]), 2)
        self.assertEqual(data["state_snapshot"]["jira_tickets"][0]["incident_id"], "INC-2049")

    def test_hinglish_detection_and_barge_in(self) -> None:
        res = _run_coro(
            voice_command(VoiceCommandRequest(transcript="Arey INC-2048 check karo aur rollback ready karo"))
        )
        data = json.loads(res.body.decode("utf-8"))
        self.assertEqual(data["detected_language"], "hi-Latn")
        approval_id = data["pending_approval"]["approval_id"]

        barge = _run_coro(
            barge_in(
                BargeInRequest(
                    reason="Operator interrupted mid-readout",
                    new_transcript="Reject rollback and check status",
                )
            )
        )
        barge_data = json.loads(barge.body.decode("utf-8"))
        self.assertIsNotNone(barge_data["state_snapshot"]["last_barge_in"])
        self.assertEqual(len(barge_data["state_snapshot"]["pending_approvals"]), 0)

        # Confirm explicit approve endpoint handles stale ID gracefully
        stale = _run_coro(approve(ApprovalDecisionRequest(approval_id=approval_id, decision="approve")))
        self.assertIn("No matching pending approval", json.loads(stale.body.decode("utf-8"))["spoken_reply"])

    def test_ui_and_pitch_routes_serve_html(self) -> None:
        index_resp = _run_coro(index())
        pitch_resp = _run_coro(pitch_deck())
        health_resp = _run_coro(health())
        connectors_resp = _run_coro(get_connectors())

        class _FakeReq:
            base_url = "https://opspulse-live.run.app/"

        card_resp = _run_coro(a2a_agent_card(_FakeReq()))
        card_data = json.loads(card_resp.body.decode("utf-8"))
        conn_data = json.loads(connectors_resp.body.decode("utf-8"))

        self.assertTrue(str(index_resp.path).endswith("index.html"))
        self.assertTrue(str(pitch_resp.path).endswith("pitch-deck.html"))
        self.assertEqual(health_resp["status"], "ok")
        self.assertEqual(card_data["protocol"], "A2A/1.0")
        self.assertEqual(len(card_data["agents"]), 4)
        self.assertIn("gemini_live_model", conn_data)
        self.assertIn("gemini_auth_mode", conn_data)

    def test_vertex_express_and_ai_studio_endpoint_routing(self) -> None:
        from app.agents import GeminiCommanderBridge

        bridge = GeminiCommanderBridge()
        bridge.api_key = "AQ.test-express-key"
        candidates = bridge._candidate_requests()
        self.assertIn("aiplatform.googleapis.com", candidates[0][0])
        self.assertIn("generativelanguage.googleapis.com", candidates[1][0])
        self.assertEqual(candidates[0][1]["x-goog-api-key"], "AQ.test-express-key")

        bridge.api_key = "AIzaTestStudioKey"
        url_ai, _ = bridge._build_endpoint_and_headers()
        self.assertIn("generativelanguage.googleapis.com", url_ai)

        bridge.gcp_project = "opspulse-live"
        bridge.gcp_region = "asia-south1"
        iam_candidates = bridge._candidate_requests(access_token="ya29.test-token")
        self.assertIn("aiplatform.googleapis.com/v1/projects/opspulse-live/locations/global", iam_candidates[0][0])
        self.assertTrue(any("us-central1-aiplatform.googleapis.com/v1/projects/opspulse-live" in c[0] for c in iam_candidates))
        self.assertEqual(iam_candidates[0][1]["Authorization"], "Bearer ya29.test-token")

    def test_live_target_chaos_and_self_healing_recovery(self) -> None:
        self.assertEqual(_run_coro(demo_target_checkout()).status_code, 500)
        _run_coro(voice_command(VoiceCommandRequest(transcript="Rollback INC-2048 now")))
        _run_coro(voice_command(VoiceCommandRequest(transcript="Haan approve kar do")))
        self.assertEqual(_run_coro(demo_target_checkout()).status_code, 200)
        probe_data = json.loads(_run_coro(probe_target_service()).body.decode("utf-8"))
        self.assertEqual(probe_data["http_status"], 200)

        _run_coro(inject_target_chaos())
        self.assertEqual(_run_coro(demo_target_checkout()).status_code, 500)

    def test_multimodal_screenshot_triage_and_dynamic_policy_and_tts(self) -> None:
        vis_resp = _run_coro(
            analyze_screenshot(ScreenshotAnalysisRequest(image_base64="data:image/png;base64,ZmFrZQ=="))
        )
        vis_data = json.loads(vis_resp.body.decode("utf-8"))
        self.assertIsNotNone(vis_data["pending_approval"])
        self.assertTrue(vis_data["state_snapshot"]["incidents"][0]["incident_id"].startswith("INC-VIS-"))

        _run_coro(
            update_policy_config(
                PolicyConfigUpdateRequest(
                    hitl_revenue_threshold_inr_per_min=5000,
                    auto_execute_medium_tickets=False,
                    daily_spend_cap_usd=25.0,
                )
            )
        )
        med = _run_coro(voice_command(VoiceCommandRequest(transcript="Create Jira ticket for INC-2049")))
        med_data = json.loads(med.body.decode("utf-8"))
        self.assertIsNotNone(med_data["pending_approval"])

        tts_resp = json.loads(_run_coro(text_to_speech(TtsRequest(text="Hello", language="en-IN"))).body.decode("utf-8"))
        self.assertEqual(tts_resp["provider"], "browser_fallback")


if __name__ == "__main__":
    unittest.main()
