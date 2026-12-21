import json
import unittest

import pandas as pd

from tools import ToolCallLimitExceeded, build_analysis_tools


class AnalysisToolsTests(unittest.TestCase):
    def setUp(self):
        self.dataframe = pd.DataFrame(
            {
                "region": ["east", "west", "east"],
                "amount": [10, 20, 30],
                "status": ["ok", "ok", "hold"],
            }
        )
        self.tools = {
            tool.name: tool
            for tool in build_analysis_tools(self.dataframe, max_tool_calls=10)
        }

    def test_grouped_mean_is_calculated_from_dataset(self):
        result = self.tools["aggregate_data"].invoke(
            {"operation": "mean", "column": "amount", "group_by": "region"}
        )
        groups = json.loads(result)["groups"]
        self.assertEqual(
            groups,
            [{"group": "east", "value": 20.0}, {"group": "west", "value": 20.0}],
        )

    def test_invalid_columns_and_operations_are_rejected(self):
        invalid_column = self.tools["preview_rows"].invoke(
            {"limit": 5, "filter_column": "secret", "filter_value": "x"}
        )
        invalid_operation = self.tools["aggregate_data"].invoke(
            {"operation": "median", "column": "amount"}
        )
        self.assertIn("Unknown column", invalid_column)
        self.assertIn("operation must be one of", invalid_operation)

    def test_profile_reports_missing_values_and_numeric_summary(self):
        dataframe = pd.DataFrame({"amount": [10, None, 30], "label": ["a", "b", "c"]})
        profile_tool = build_analysis_tools(dataframe)[0]
        profile = json.loads(profile_tool.invoke({}))
        columns = {column["column"]: column for column in profile["columns"]}
        self.assertEqual(columns["amount"]["missing"], 1)
        self.assertEqual(columns["amount"]["numeric_summary"]["mean"], 20.0)

    def test_preview_filter_and_limit_are_bounded(self):
        result = self.tools["preview_rows"].invoke(
            {"limit": 1, "filter_column": "region", "filter_value": "east"}
        )
        payload = json.loads(result)
        self.assertEqual(payload["row_count"], 2)
        self.assertEqual(len(payload["rows"]), 1)

    def test_numeric_filter_applies_comparison_and_caps_rows(self):
        result = self.tools["filter_numeric_rows"].invoke(
            {"column": "amount", "operator": "gt", "value": 15, "limit": 1}
        )
        payload = json.loads(result)
        self.assertEqual(payload["matched_count"], 2)
        self.assertEqual(len(payload["rows"]), 1)
        self.assertTrue(payload["truncated"])
        self.assertEqual(payload["rows"][0]["amount"], 20)

    def test_numeric_filter_rejects_unknown_and_non_numeric_columns(self):
        unknown = self.tools["filter_numeric_rows"].invoke(
            {"column": "secret", "operator": "gt", "value": 4}
        )
        non_numeric = self.tools["filter_numeric_rows"].invoke(
            {"column": "status", "operator": "gt", "value": 4}
        )
        self.assertIn("Unknown column", json.loads(unknown)["error"])
        self.assertIn("require a numeric column", json.loads(non_numeric)["error"])

    def test_numeric_filter_supports_inclusive_comparisons(self):
        result = self.tools["filter_numeric_rows"].invoke(
            {"column": "amount", "operator": "gte", "value": 20}
        )
        payload = json.loads(result)
        self.assertEqual(payload["matched_count"], 2)
        self.assertEqual(
            [row["amount"] for row in payload["rows"]],
            [20, 30],
        )

    def test_numeric_filter_between_includes_both_bounds_in_one_call(self):
        dataframe = pd.DataFrame(
            {"rating": [1.9, 2.0, 2.5, 3.0, 3.1, None]}
        )
        range_tool = next(
            tool
            for tool in build_analysis_tools(dataframe, max_tool_calls=1)
            if tool.name == "filter_numeric_rows"
        )
        result = range_tool.invoke(
            {
                "column": "rating",
                "operator": "between",
                "value": 2,
                "upper_value": 3,
            }
        )
        payload = json.loads(result)
        self.assertEqual(payload["matched_count"], 3)
        self.assertEqual([row["rating"] for row in payload["rows"]], [2.0, 2.5, 3.0])
        with self.assertRaises(ToolCallLimitExceeded):
            range_tool.invoke(
                {
                    "column": "rating",
                    "operator": "between",
                    "value": 2,
                    "upper_value": 3,
                }
            )

    def test_numeric_filter_between_rejects_reversed_bounds(self):
        result = self.tools["filter_numeric_rows"].invoke(
            {
                "column": "amount",
                "operator": "between",
                "value": 30,
                "upper_value": 20,
            }
        )
        self.assertIn("less than or equal", json.loads(result)["error"])

    def test_chart_requests_validate_type_and_column_types(self):
        invalid_type = self.tools["prepare_chart"].invoke(
            {"chart_type": "pie", "x": "region", "y": "amount"}
        )
        invalid_histogram = self.tools["prepare_chart"].invoke(
            {"chart_type": "histogram", "x": "region"}
        )
        self.assertIn("chart_type must be", json.loads(invalid_type)["error"])
        self.assertIn("numeric x column", json.loads(invalid_histogram)["error"])

    def test_histogram_prepares_bounded_chart_data(self):
        result = self.tools["prepare_chart"].invoke(
            {"chart_type": "histogram", "x": "amount"}
        )
        payload = json.loads(result)
        self.assertEqual(payload["chart_type"], "histogram")
        self.assertEqual(sum(point["count"] for point in payload["data"]), 3)

    def test_tool_call_budget_stops_additional_analysis(self):
        only_tool = build_analysis_tools(self.dataframe, max_tool_calls=1)[0]
        only_tool.invoke({})
        with self.assertRaises(ToolCallLimitExceeded):
            only_tool.invoke({})


if __name__ == "__main__":
    unittest.main()
