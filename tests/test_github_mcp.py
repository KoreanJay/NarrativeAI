"""Offline tests. No MCP dependency, GitHub token or network needed."""
import asyncio
from dataclasses import dataclass
import unittest
from unittest.mock import AsyncMock

from github_mcp_client import UploadError, prepare_report, remote_path, report_text, send_with_session


SYNTHETIC = {
    "created_at_utc": "2026-12-02T01:13:19+00:00",
    "mode": "deterministic_mock_NOT_REAL_AI",
    "rubric_version": "SYNTHETIC_DEMO_NOT_VALIDATED_v0",
    "prompt_version": "pilot-v1-independent",
    "models": {"A": "MOCK_A_NO_LLM", "B": "MOCK_B_NO_LLM"},
    "repeats_per_agent": 2,
    "total_case_dimensions": 4,
    "total_rating_attempts": 16,
    "completed_rating_attempts": 16,
    "matched_a_b_runs": 8,
    "cross_model_exact_agreement_pct": 25.0,
    "cross_model_mae": 1.125,
    "human_review_queue_count": 4,
    "by_dimension": {"agency": {"cases": 2, "needs_review": 2},
                     "meaning_making": {"cases": 2, "needs_review": 2}},
}


@dataclass
class FakeTool:
    name: str


@dataclass
class FakeTools:
    tools: list[FakeTool]


class SafeReportTests(unittest.TestCase):
    def test_only_aggregate_allowlisted(self):
        raw = dict(SYNTHETIC)
        raw["narrative"] = "SENSITIVE NARRATIVE DO NOT UPLOAD"
        raw["evidence_quote"] = "PRIVATE EVIDENCE"
        raw["participant_id"] = "P001"
        output = report_text(prepare_report(raw))
        self.assertNotIn("SENSITIVE", output)
        self.assertNotIn("PRIVATE", output)
        self.assertNotIn("P001", output)
        self.assertIn("synthetic_aggregate_only", output)
        self.assertNotIn("warning", output)

    def test_live_refused(self):
        raw = dict(SYNTHETIC, mode="live_api")
        with self.assertRaises(UploadError):
            prepare_report(raw)

    def test_sensitive_model_identifier_refused(self):
        raw = dict(SYNTHETIC)
        raw["models"] = {"A": "my private story: xyz", "B": "MOCK_B"}
        with self.assertRaises(UploadError):
            prepare_report(raw)

    def test_safe_path(self):
        path = remote_path(report_text(prepare_report(SYNTHETIC)), unique="1234abcd")
        self.assertTrue(path.startswith("reports/mock_"))
        self.assertTrue(path.endswith("_1234abcd.json"))

    def test_remote_mcp_tool_called(self):
        class FakeSession:
            async def list_tools(self):
                return FakeTools([FakeTool("create_or_update_file")])
            call_tool = AsyncMock(return_value=type("Result", (), {"isError": False})())
        s = FakeSession()
        asyncio.run(send_with_session(s, '{"synthetic":true}', 'reports/mock_demo.json'))
        s.call_tool.assert_awaited_once()
        tool, args = s.call_tool.await_args.args
        self.assertEqual(tool, "create_or_update_file")
        self.assertEqual(args["owner"], "KoreanJay")
        self.assertEqual(args["repo"], "NarrativeAI")
        self.assertEqual(args["branch"], "main")
        self.assertNotIn("sha", args)

    def test_remote_error_is_detected_v2(self):
        class FakeSession:
            async def list_tools(self):
                return FakeTools([FakeTool("create_or_update_file")])
            call_tool = AsyncMock(return_value=type("Result", (), {"is_error": True})())
        with self.assertRaises(UploadError):
            asyncio.run(send_with_session(FakeSession(), "{}", "reports/mock_demo.json"))

    def test_missing_remote_tool(self):
        class FakeSession:
            async def list_tools(self):
                return FakeTools([])
        with self.assertRaises(UploadError):
            asyncio.run(send_with_session(FakeSession(), "{}", "reports/x.json"))


if __name__ == "__main__":
    unittest.main()
