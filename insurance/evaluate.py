"""Run with python -m insurance.evaluate."""
import csv
from statistics import mean
from .pipeline import ROOT, VectorStore, demo

# Source + contiguous evidence span, independent of chunk IDs.
CASES = [
    ("What flood elevation evidence is required?", "manual.md", "a current elevation certificate and a site drainage plan"),
    ("What backup power should flood controls include?", "manual.md", "a tested sump pump with backup power"),
    ("How long is the flood business interruption waiting period?", "manual.md", "waiting period for flood is 72 hours"),
    ("How do paid losses affect the flood aggregate?", "manual.md", "Prior paid flood losses in the term reduce the available balance"),
    ("What wildfire vegetation evidence is needed?", "manual.md", "defensible space photographs and a vegetation clearance inspection"),
    ("Which roof and vent controls apply to wildfire?", "manual.md", "ember-resistant vents and a noncombustible roof"),
    ("What is the wildfire waiting period?", "manual.md", "wildfire business interruption waiting period is 48 hours"),
    ("What documentation supports smoke remediation?", "manual.md", "a contamination assessment and itemized remediation invoices"),
    ("How many years of loss runs are required?", "manual.md", "five years of currently valued loss runs"),
    ("What goes into TIV?", "manual.md", "building plus contents at one location"),
    ("Who can approve terms?", "manual.md", "Only a human underwriter may approve terms"),
    ("What are the warehouse building and contents values?", "submission.md", "building value of $3,200,000 and contents of $800,000"),
    ("Which hazard tiers were assigned to Harbor Works?", "submission.md", "elevated flood exposure and standard wildfire exposure"),
    ("What did the broker omit?", "submission.md", "omitted the drainage plan"),
    ("How much was paid on the 2024 flood claim?", "losses.md", "$180,000 paid for damaged inventory"),
    ("Were there any wildfire claims?", "losses.md", "No wildfire claims were reported"),
    ("What was paid for theft?", "losses.md", "theft claim closed with $12,000 paid"),
    ("What is the standard flood deductible?", "schedule.json v1", "Flood Standard deductible per occurrence is 1% of location TIV with a minimum of $25,000"),
    ("What is the minimum for elevated flood?", "schedule.json v1", "Flood Elevated deductible per occurrence is 3% of location TIV with a minimum of $75,000"),
    ("What is the standard wildfire sublimit?", "schedule.json v1", "Wildfire Standard sublimit is $2,000,000"),
    ("What is the elevated wildfire sublimit?", "schedule.json v1", "Wildfire Elevated sublimit is $750,000"),
]


def evaluate():
    summary, details = [], []
    for strategy in ("Fixed", "Semantic"):
        index = VectorStore(demo(), strategy)
        for rerank in (False, True):
            ranks = []
            for query, source, evidence in CASES:
                hits = index.search(query, rerank)
                rank = next((i for i, c in enumerate(hits, 1)
                             if c.source == source and evidence in c.text), 0)
                ranks.append(rank)
                details.append(dict(strategy=strategy, rerank=rerank, query=query,
                                    source=source, evidence=evidence, rank=rank,
                                    results=" | ".join(c.cite for c in hits)))
            summary.append({"Splitter": strategy, "Rerank": rerank, "Chunks": len(index.chunks),
                            "Hit@1": mean(r == 1 for r in ranks),
                            "Hit@3": mean(r > 0 for r in ranks),
                            "MRR@3": mean(1/r if r else 0 for r in ranks)})
    return summary, details


if __name__ == "__main__":
    summary, details = evaluate()
    with (ROOT / "results.csv").open("w", encoding="utf8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=details[0])
        writer.writeheader()
        writer.writerows(details)
    for row in summary:
        print(row)
