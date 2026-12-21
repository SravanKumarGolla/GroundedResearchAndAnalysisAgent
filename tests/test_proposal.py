import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from insurance.activity import Activity
from insurance.proposal_view import analyze
from insurance.proposal_research import Investigation

from streamlit.testing.v1 import AppTest

from insurance.proposal import Brief, FollowUp, prepare_questions, review


def sample(peril):
    file = Path(__file__).resolve().parents[1] / "insurance" / "samples" / f"{peril}-proposal.pdf"
    return review(file.name, file.read_bytes(), peril)


class ProposalTests(unittest.TestCase):
    @patch("insurance.proposal_view.broker_questions", return_value=[])
    @patch("insurance.proposal_research.generate")
    def test_live_activity(self, planner, questions):
        import json
        def plan(prompt, schema):
            payload = json.loads(prompt[prompt.index("{"):])
            return Investigation(account=next(iter(payload["records"])), document="Claims")
        planner.side_effect = plan
        slot = Mock()
        file = Path(__file__).resolve().parents[1] / "insurance/samples/Flood-proposal.pdf"
        result, _ = analyze(file.name, file.read_bytes(), "Flood", False, Activity(slot))
        frames = [call.args[0] for call in slot.html.call_args_list]
        stages = ["Reading document", "Checking terms", "Searching and reranking",
                  "Matching elevated", "Selecting a document", "Reviewing ", "Drafting broker"]
        indices = [next(i for i, frame in enumerate(frames) if stage in frame) for stage in stages]
        self.assertEqual(indices, sorted(indices))
        label, rows = result["activity"]
        self.assertIn("8 guidelines · 2 accounts · 1 follow-up", label)
        self.assertIn("AI · ", rows["follow"]["detail"])
        self.assertIn("Claims", rows["follow"]["detail"])
        self.assertEqual(rows["insights"]["state"], "warning")
        self.assertTrue(all(r["state"] in ("done", "warning", "skipped") for r in rows.values()))
        self.assertNotIn("step running", frames[-1])

    @patch("insurance.proposal_view.broker_questions", return_value=[])
    @patch("insurance.proposal_research.generate", return_value=None)
    def test_no_matching_account(self, planner, questions):
        result, _ = analyze("sample.txt", b"Peril: Flood", "Flood", False, Activity(Mock()))
        label, rows = result["activity"]
        self.assertIn("0 accounts", label)
        self.assertNotIn("follow-up", label)
        self.assertEqual(rows["follow"]["state"], "skipped")
        self.assertEqual(rows["missing"]["state"], "warning")

    def test_broker_questions(self):
        case = sample("Flood")
        requirements = {row["Check"]: row["Requirement"] for row in case["issues"]}
        draft = Brief(questions=[FollowUp(check=key, significance="Check.", question="Refer internally.")
                                 for key in ("Prior catastrophe loss", "Requested deductible", "Unknown")])
        questions = prepare_questions(draft, requirements, case)
        self.assertEqual(len(questions), 2)
        self.assertIn("loss date", questions[0].question)
        self.assertIn("$120,000", questions[1].question)

    def test_sample_terms(self):
        flood = sample("Flood")
        self.assertEqual((flood["decision"], flood["minimum"], flood["gap"]), ("Defer", 120000, 70000))
        self.assertEqual(len(flood["issues"]), 6)
        self.assertIn("p.2", flood["issues"][-1]["Proposal evidence"])
        fire = sample("Wildfire")
        self.assertEqual((fire["decision"], fire["minimum"], fire["gap"]), ("Recommend approval", 50000, 0))

    def test_incomplete_and_conflicting_submissions(self):
        text = "\n".join(sample("Wildfire")["pages"].values())
        for old, new in [
            ("Locations: 1", "Locations: 2"), ("Tier verified: Yes", "Tier verified: No"),
            ("Peril: Wildfire", "Peril: Flood"), ("$50,000", "$49,999"),
            ("$600,000", "$60,00"), ("Prior catastrophe loss: No", "Prior catastrophe loss: Yes"),
            ("Hazard tier: Standard", "Hazard tier: Unknown"),
            ("Current five-year loss runs: Yes", ""),
            ("Noncombustible roof: Yes", "Noncombustible roof: No"),
            ("$50,000", "$50,000\nApplied deductible: $90,000"),
        ]:
            with self.subTest(field=old):
                case = review("case.txt", text.replace(old, new).encode(), "Wildfire")
                self.assertEqual(case["decision"], "Defer")

    @patch("insurance.proposal_research.generate", return_value=None)
    @patch("insurance.proposal_view.broker_questions")
    def test_workflow(self, questions, planner):
        questions.return_value = [FollowUp(check="Requested deductible", significance="Below minimum.",
                                           question="Confirm revised terms?")]
        app = AppTest.from_file("../pages/2_Underwriting_Decision_Support.py", default_timeout=40).run()
        self.assertFalse(app.exception)
        app.checkbox(key="new_proposal_shared").uncheck().run()
        file = Path(__file__).resolve().parents[1] / "insurance/samples/Flood-proposal.pdf"
        app.file_uploader[0].upload(file.name, file.read_bytes(), "application/pdf").run()
        def generate():
            next(button for button in app.button if button.label == "Generate AI Insights").click().run()
            self.assertFalse(app.exception)
        generate()
        self.assertTrue(any("Analysis complete" in e.label for e in app.expander))
        self.assertIn("$70,000", [m.value for m in app.metric])
        self.assertIn("Confirm revised terms?", [t.value for t in app.text])
        self.assertNotIn("Approve", app.selectbox[-1].options)
        app.selectbox(key="proposal_source").select("Try sample proposal").run()
        app.selectbox(key="proposal_peril").select("Wildfire").run()
        self.assertFalse(app.metric)
        self.assertFalse(any("Analysis complete" in e.label for e in app.expander))
        questions.side_effect = TimeoutError
        generate()
        self.assertTrue(any("Recommend approval" in s.value for s in app.success))
        self.assertTrue(any("unavailable" in s.value for s in app.info))
        app.selectbox[-1].select("Approve")
        app.text_input[-1].set_value("Reviewer")
        app.text_area[-1].set_value("Confirmed controls")
        next(b for b in app.button if b.label == "Record session decision").click().run()
        self.assertTrue(any("Confirmed controls" in t.value for t in app.text))
