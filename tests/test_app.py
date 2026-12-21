import os
import unittest
from unittest.mock import patch

from app import (
    _safe_error_detail,
    _structured_response_or_grounded_fallback,
)
from langchain_core.messages import ToolMessage
from schemas import CSVAnalysisResponse


class SafeErrorDetailTests(unittest.TestCase):
    def test_redacts_configured_key_and_bearer_tokens(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-secret-key"}):
            detail = _safe_error_detail(
                RuntimeError(
                    "Incorrect API key: test-secret-key; "
                    "Authorization: Bearer abc123token"
                )
            )

        self.assertNotIn("test-secret-key", detail)
        self.assertNotIn("abc123token", detail)
        self.assertIn("[REDACTED]", detail)

    def test_limits_multiline_error_details(self):
        detail = _safe_error_detail(RuntimeError("failure\n" + "x" * 600))
        self.assertNotIn("\n", detail)
        self.assertEqual(len(detail), 500)

    def test_wraps_plain_final_answer_only_after_successful_analysis_tool(self):
        tool_result = ToolMessage(
            content='{"matched_count": 2, "rows": []}',
            name="filter_numeric_rows",
            tool_call_id="call_1",
        )
        response = _structured_response_or_grounded_fallback(
            None,
            "Jacket (2.5) and Sweater (2.8).",
            [tool_result],
        )

        self.assertIsInstance(response, CSVAnalysisResponse)
        self.assertEqual(response.status, "answered")
        self.assertEqual(response.answer, "Jacket (2.5) and Sweater (2.8).")

    def test_does_not_wrap_plain_answer_after_failed_analysis_tool(self):
        tool_error = ToolMessage(
            content='{"error": "Unknown column"}',
            name="filter_numeric_rows",
            tool_call_id="call_2",
        )
        response = _structured_response_or_grounded_fallback(
            None,
            "Here are the results.",
            [tool_error],
        )

        self.assertIsNone(response)


if __name__ == "__main__":
    unittest.main()
