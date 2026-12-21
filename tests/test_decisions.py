from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pypdf import PdfReader
from streamlit.testing.v1 import AppTest
from insurance.decisions import assess, history, save, scenario, focus
from insurance.report import report
from insurance.synthetic import CASES, documents


class Decisions(unittest.TestCase):
    def test_financials(self):
        rows = [assess(c) for c in CASES]
        self.assertEqual(sum(r["reserve"] for r in rows), 545000)
        self.assertEqual(sum(r["recommendation"]=="Approve" for r in rows), 3)
        self.assertEqual(rows[0]["requested"], 1000000)
        self.assertEqual(scenario(rows[0],5,500000,True)[0], 200000)
        self.assertEqual(rows[0]["deductible"],120000)
        self.assertEqual(focus("Are there open claims?"), "Claims")
        docs = {k:v.replace("$120,000","$123,000") for k,v in documents("HW-27", search=True).items()}
        with patch("insurance.decisions.documents", return_value=docs), self.assertRaises(ValueError):
            assess(CASES[0])

    def test_report(self):
        snap = dict(row=assess(CASES[0]), question="Terms < & >?", answer="See [1]",
                    evidence=[dict(source="HW-27-POL", text="Draft terms")])
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.db"
            with self.assertRaises(ValueError):
                save(snap,None,"","",path)
            for decision in ("Refer","Approve with conditions"):
                save(snap,decision,"Reviewer","Need documentation",path)
            records = history("HW-27",path)
            self.assertEqual(len(records),2)
            self.assertFalse(history("BR-27",path))
            pdf = PdfReader(BytesIO(report(snap,records[0])))
            body = "".join(p.extract_text() for p in pdf.pages)
            for expected in ("Approve with conditions","$120,000","Need documentation","HW-27-POL"):
                self.assertIn(expected,body)

    def test_workflow(self):
        with TemporaryDirectory() as tmp, patch("insurance.decisions.DATABASE",Path(tmp)/"test.db"), \
                patch("insurance.cloud.STATE", Path(tmp)/"missing"):
            app=AppTest.from_file("../pages/2_Underwriting_Decision_Support.py",default_timeout=40).run()
            def click(label):
                next(b for b in app.button if b.label==label).click().run()
                self.assertFalse(app.exception)
            click("Review Proposal for Approval")
            self.assertIn("$120,000",[m.value for m in app.metric])
            app.slider[0].set_value(5).run()
            self.assertIn("$200,000",[m.value for m in app.metric])
            app.radio[-1].set_value("Refer")
            app.text_input[0].set_value("Test")
            app.text_area[-1].set_value("Missing report")
            click("Save decision")
            self.assertEqual(history()[0]["choice"],"Refer")
            app.selectbox[0].select_index(1).run()
            self.assertFalse(app.metric)
            app.selectbox[0].select("All accounts").run()
            click("Review Portfolio")
            self.assertIn("$545,000",[m.value for m in app.metric])
