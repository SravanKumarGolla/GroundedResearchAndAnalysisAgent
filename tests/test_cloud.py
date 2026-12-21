import math
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from insurance.cloud import CloudSearch, fit, fuse, sparse


class CloudTests(unittest.TestCase):
    def setUp(self):
        self.stats = fit([{"text": "fire fire"}, {"text": "water loss"}])

    def test_bm25(self):
        doc = sparse("fire fire", self.stats)
        query = sparse("fire", self.stats, query=True)
        self.assertEqual(doc["indices"], query["indices"])
        self.assertAlmostEqual(doc["values"][0]*query["values"][0], math.log(2)*5/3.5)
        self.assertEqual(sparse("unknown", self.stats, True)["indices"], [])

    def test_fusion(self):
        a, b, c = (SimpleNamespace(id=i) for i in range(3))
        self.assertEqual(fuse([[a, b], [c, b]]), [b, a, c])

    def test_sparse_only_no_embedding(self):
        store = CloudSearch.__new__(CloudSearch)
        store.account = "HW-27"
        store.stats, store.mode, store.ns = self.stats, "BM25", "test"
        store.lexical = Mock()
        store.lexical.query.return_value.matches = [
            SimpleNamespace(id="7", metadata=dict(title="Guide", number=2, text="fire"))
        ]
        self.assertEqual(store.search("unknown"), [])
        store.lexical.query.assert_not_called()
        self.assertEqual("Guide · §2", store.search("fire")[0].cite)
        self.assertEqual(store.lexical.query.call_args.kwargs["namespace"], "test")
        self.assertEqual(store.lexical.query.call_args.kwargs["filter"], {"account": {"$eq": "HW-27"}})
