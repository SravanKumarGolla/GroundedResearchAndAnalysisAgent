"""Account-scoped retrieval checks on the ten renewal questions."""
from .cloud import CloudSearch
from .synthetic import CASES

TARGETS = {
    "HW-27": ("POL", "$120,000"), "CG-27": ("ENG", "transfer switch failed"),
    "BR-27": ("ENG", "wood shingles"), "MT-27": ("POL", "$25,000"),
    "SL-27": ("CLM", "interval meter readings"), "QP-27": ("SUB", "same tooling twice"),
    "AC-27": ("POL", "failed cleaning trial"), "DL-27": ("CLM", "provisional estimate"),
    "MF-27": ("POL", "$225,000"), "VS-27": ("ENG", "closed the recommendation"),
}


def benchmark():
    store = CloudSearch()
    results = []
    for case in CASES:
        code = store.account = case["code"]
        kind, span = TARGETS[code]
        for mode, rerank in (("Dense", False), ("BM25", False), ("Hybrid", False), ("Hybrid", True)):
            store.mode = mode
            hits = store.search(case["question"], rerank, k=3)
            rank = next((i for i, h in enumerate(hits, 1)
                         if h.source.split()[0] == f"{code}-{kind}" and span in h.text), 0)
            results.append({"Account": code, "Question": case["question"],
                            "Method": mode + (" + rerank" if rerank else ""),
                            "Target": f"{code}-{kind}", "Evidence": span, "Rank": rank,
                            "Hit@1": int(rank==1), "Hit@3": int(rank>0), "MRR@3": 1/rank if rank else 0})
    return results
