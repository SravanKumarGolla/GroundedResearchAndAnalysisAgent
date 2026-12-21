import io
import re
import unittest
from zipfile import ZipFile

from insurance.pipeline import VectorStore, RULES
from insurance.synthetic import CASES, TYPES, archive, documents, packet


class LibraryTests(unittest.TestCase):
    def test_complete_packet(self):
        docs = documents()
        self.assertEqual(len(docs), 50)
        self.assertEqual(len(set(docs.values())), 50)
        with ZipFile(io.BytesIO(archive())) as bundle:
            self.assertEqual(sum(p.endswith(".md") for p in bundle.namelist()), 50)
            self.assertIsNone(bundle.testzip())
        rows = packet()
        self.assertEqual(set(docs), {row["title"] for row in rows})
        for row in rows:
            self.assertEqual(row["title"].split()[0].rsplit("-", 1)[0], row["account"])
            self.assertTrue(row["text"].startswith("## "))

    def test_case_financials(self):
        def amounts(section):
            return [int(n.replace(",", "")) for n in re.findall(r"\$([\d,]+)\b", section)]

        for case in CASES:
            with self.subTest(code=case["code"]):
                docs = {key.split()[0].rsplit("-", 1)[1]: text for key, text in documents(case["code"]).items()}
                self.assertEqual(set(docs), set(TYPES))
                building, contents, tiv, income = amounts(docs["SUB"].split("## Statement of values")[1].split("##")[0])
                self.assertEqual(building + contents, tiv)
                paid, reserve, incurred = amounts(docs["CLM"].split("## Financial position")[1].split("##")[0])
                self.assertEqual(paid + reserve, incurred)
                tier = re.search(r"The (standard|elevated)", docs["UW"])[1].title()
                rate, floor, limit = RULES[case["peril"]][tier]
                raw = tiv * rate // 100
                self.assertEqual(amounts(docs["POL"])[:4], [max(raw, floor), tiv, floor, limit])
                self.assertEqual(amounts(docs["UW"])[:4], [tiv, raw, floor, max(raw, floor)])

    def test_starter_evidence(self):
        evidence = {"HW": "$120,000", "CG": "transfer switch failed", "BR": "wood shingles",
                    "MT": "$25,000", "SL": "interval meter readings", "QP": "same tooling twice",
                    "AC": "failed cleaning trial", "DL": "provisional estimate", "MF": "$225,000",
                    "VS": "closed the recommendation"}
        for case in CASES:
            code = case["code"]
            index = VectorStore(documents(code, search=True), "Semantic")
            hits = index.search(case["question"])
            self.assertTrue(all(hit.source.startswith(code) for hit in hits))
            self.assertIn(evidence[code[:2]], " ".join(hit.text for hit in hits), code)
