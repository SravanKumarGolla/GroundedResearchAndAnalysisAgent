from unittest import TestCase
from unittest.mock import Mock, patch
from langchain_core.messages import AIMessage
from insurance.pipeline import Chunk
from insurance.quality import risk, score, verify_lines, suggested_methods
from insurance.research import research


class QualityTests(TestCase):
    def test_suggestion_uses_supported_answers_then_relevance_then_time(self):
        base = dict(answer="Claim [1]", checks=[{"verdict":"Supported"}],
                    support=1, faithfulness=1, relevance=.84, response=6.726)
        rows = [dict(base, method="Dense", faithfulness=.667),
                dict(base, method="BM25"),
                dict(base, method="Hybrid", faithfulness=.667),
                dict(base, method="Hybrid + rerank", relevance=.814, response=8.884)]
        self.assertEqual(suggested_methods(rows), ["BM25"])
        rows[-1].update(relevance=.84, response=5)
        self.assertEqual(suggested_methods(rows), ["Hybrid + rerank"])
        rows[1].update(response=5)
        self.assertEqual(suggested_methods(rows), ["BM25", "Hybrid + rerank"])
        rows[1].update(relevance=None)
        rows[-1].update(checks=[{"verdict":"Contradicted"}])
        self.assertEqual(suggested_methods(rows), [])

    def test_reference_scope(self):
        judge = Mock(return_value=("Contradicted", "Amount differs"))
        checks = verify_lines("Loss [2]\nMissing\nInvalid [0][3]",
                              [{"text":"Other"},{"text":"Cited"}], judge)
        judge.assert_called_once_with("Loss", ["Cited"])
        self.assertEqual([c["verdict"] for c in checks], ["Contradicted","Invalid","Invalid"])

    def test_failed_metric_and_conflict(self):
        row = dict(answer="Loss [1]", evidence=[{"text":"Paid"}], question="Claim?",
                   issues=[], relevance=None, support=None)
        judge = Mock()
        judge.faithfulness.return_value = 1.
        judge.relevance.return_value = float("nan")
        judge.verify.return_value = ("Unsupported", "Missing detail")
        score(row, judge)
        self.assertIsNone(row["relevance"])
        self.assertEqual(row["support"], 0)
        self.assertEqual(risk(row), "Review flagged lines")
        judge.faithfulness.assert_called_once_with("Claim?", "Loss", ["Paid"])

    def test_follow_up_timings(self):
        store, model = Mock(), Mock()
        store.search.return_value = [Chunk("POL",1,"Flood")]
        model.bind_tools.return_value.invoke.side_effect = [
            AIMessage(content="",tool_calls=[dict(name="retrieve",args={"query":"follow-up"},id="1")]),
            AIMessage(content="Flood [1]"),
        ]
        times = {"retrieval":0, "generation":0}
        with patch("insurance.research.perf_counter",side_effect=[0,1,2,5,6,8,9,13]):
            answer, passages, queries = research(store,"test",False,model,times)
        self.assertEqual(times, {"retrieval":3,"generation":7})
        self.assertEqual(queries, ["test","follow-up"])

    def test_judge_unavailable(self):
        row = dict(answer="Claim [1]", evidence=[{"text":"Paid"}], question="Claim?",
                   issues=[], relevance=None, support=None, faithfulness=None)
        judge = Mock()
        judge.verify.side_effect = TimeoutError
        judge.faithfulness.side_effect = TimeoutError
        judge.relevance.return_value = .7
        score(row, judge)
        self.assertEqual(risk(row),"Incomplete checks")
        self.assertIsNone(row["support"])
        self.assertEqual(row["relevance"], .7)
