import io
import unittest
from unittest.mock import Mock

from langchain_core.messages import AIMessage
from pypdf import PdfWriter
from streamlit.testing.v1 import AppTest

from insurance.evaluate import CASES, evaluate
from insurance.pipeline import VectorStore, demo, load_document, scenario, split
from insurance.research import research


class InsuranceTests(unittest.TestCase):
    def test_scenario(self):
        result, reasons = scenario("Flood", "Elevated", 3200000, 800000, False, True)
        self.assertEqual(result["Deductible"], 120000)
        self.assertEqual(len(reasons), 2)
        self.assertEqual(scenario("Wildfire", "Standard", 10, 0, True, False)[0]["Deductible"], 50000)
        self.assertIsNone(scenario("Flood", "Unknown", 10, 0, True, False)[0])
        with self.assertRaises(ValueError):
            scenario("Flood", "Standard", 0, 0, True, False)

    def test_load(self):
        docs = load_document("sample.txt", b"Insured warehouse")
        self.assertFalse(VectorStore(docs, "Semantic").search("flood"))
        pdf = PdfWriter()
        pdf.add_blank_page(width=100, height=100)
        data = io.BytesIO()
        pdf.write(data)
        with self.assertRaisesRegex(ValueError, "OCR"):
            load_document("blank.pdf", data.getvalue())

    def test_split(self):
        self.assertEqual(len(list(split("Flood water damage. Roof tile replacement.", "Semantic"))), 2)
        parts = list(split(" ".join(map(str, range(40))), "Fixed"))
        self.assertEqual(parts[0].split()[-6:], parts[1].split()[:6])

    def test_benchmark(self):
        rows, details = evaluate()
        self.assertEqual(len(rows), 4)
        self.assertEqual(len(details), 4*len(CASES))
        for _, source, span in CASES:
            self.assertIn(span, demo()[source])

    def test_agent(self):
        model = Mock()
        model.bind_tools.return_value.invoke.side_effect = [
            AIMessage(content="", tool_calls=[dict(name="retrieve", args={"query": "flood"}, id="x")]),
            AIMessage(content="[1]"),
            AIMessage(content="Flood [1]"),
            AIMessage(content="Unsupported [99]"),
            AIMessage(content="Unsupported [99]"),
        ]
        store = VectorStore(demo(), "Semantic")
        answer, _, searches = research(store, "xyz", True, model)
        self.assertEqual(searches, ["xyz", "flood"])
        self.assertEqual(answer, "Flood [1]")
        self.assertIsNone(research(store, "flood", True, model)[0])

    def test_review_page(self):
        page = AppTest.from_file("../pages/1_Property_Review.py", default_timeout=30).run()
        page.button[0].click().run()
        self.assertFalse(page.exception)
        self.assertEqual([m.value for m in page.metric], ["$120,000", "$80,000"])
        self.assertTrue(any("72 hours" in item.value for item in page.text))
