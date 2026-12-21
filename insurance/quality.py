"""Compare the existing agent across the same four Pinecone configurations."""
import re
from datetime import datetime, timezone
from math import isfinite
from time import perf_counter

from agent import _get_model_configuration
from .cloud import CloudSearch
from .research import research

METHODS = (("Dense", False), ("BM25", False), ("Hybrid", False), ("Hybrid", True))
CITATION = re.compile(r"\[(\d+)\]")


def context(item):
    # Keep the document identity that the agent saw, including the insured's name.
    return f"{item['source']}\n{item['text']}" if item.get("source") else item["text"]


def verify_lines(answer, evidence, judge):
    """Judge each answer line against its own references, not the entire packet."""
    checks = []
    for line in answer.splitlines():
        if not line.strip():
            continue
        refs = list(dict.fromkeys(int(n) for n in CITATION.findall(line)))
        claim = CITATION.sub("", line).strip()
        valid = bool(refs and claim) and all(1 <= n <= len(evidence) for n in refs)
        verdict, reason = "Invalid", "Missing or invalid passage reference."
        if valid:
            sources = [context(evidence[n-1]) for n in refs]
            try:
                verdict, reason = judge(claim, sources)
            except Exception as exc:
                verdict, reason = "Unavailable", f"Review failed ({type(exc).__name__})."
        checks.append(dict(line=line, refs=refs, verdict=verdict, reason=reason))
    return checks


def score(row, judge):
    answer = row["answer"]
    contexts = [context(e) for e in row["evidence"]]
    text = CITATION.sub("", answer).strip()
    for key in ("faithfulness", "relevance"):
        try:
            value = float(getattr(judge, key)(row["question"], text, contexts))
            if not isfinite(value):
                raise ValueError("Undefined score")
            row[key] = value
        except Exception as exc:
            row["issues"].append(f"{key.title()} unavailable ({type(exc).__name__})")
    row["checks"] = verify_lines(answer, row["evidence"], judge.verify)
    if row["checks"] and all(c["verdict"] != "Unavailable" for c in row["checks"]):
        row["support"] = sum(c["verdict"] == "Supported" for c in row["checks"]) / len(row["checks"])
    if row["support"] is None:
        row["issues"].append("Citation support incomplete")


def risk(row):
    if not row["answer"]:
        return "No answer"
    if any(c["verdict"] in ("Invalid", "Unsupported", "Contradicted") for c in row["checks"]):
        return "Review flagged lines"
    if row["faithfulness"] is not None and row["faithfulness"] < 1:
        return "Check unsupported claims"
    if row["support"] is None or row["faithfulness"] is None:
        return "Incomplete checks"
    return "No flags detected"


def suggested_methods(rows):
    """Rank fully supported answers at the precision shown in the table."""
    eligible = [r for r in rows if r["answer"] and r["checks"]
                and all(c["verdict"] == "Supported" for c in r["checks"])
                and r["faithfulness"] == 1 and r["support"] == 1
                and r["relevance"] is not None and isfinite(r["relevance"]) and r["relevance"] > 0
                and r["response"] is not None and isfinite(r["response"])]
    if not eligible:
        return []

    def rank(row):
        return round(row["relevance"], 3), -round(row["response"], 3)

    best = max(map(rank, eligible))
    return [r["method"] for r in eligible if rank(r) == best]


def compare(account, question, progress=None):
    from .quality_judge import QualityJudge

    provider, _, model, _ = _get_model_configuration()
    store = CloudSearch(account=account)
    judge = QualityJudge(store.pc)
    rows = []
    for mode, rerank in METHODS:
        store.mode = mode
        method = mode + (" + rerank" if rerank else "")
        row = dict(method=method, question=question, answer=None, evidence=[], checks=[], queries=[],
                   issues=[], retrieval=0., generation=0., evaluation=0., response=None,
                   faithfulness=None, relevance=None, support=None)
        if progress:
            progress(method, "Generating answer")
        start = perf_counter()
        try:
            answer, passages, queries = research(store, question, rerank, timings=row)
            row["response"] = perf_counter()-start
            row["queries"] = queries
            row["evidence"] = [dict(source=p.cite.replace(" · Fictional ·", " ·"), text=p.text)
                               for p in passages]
            row["answer"] = answer
            if not answer:
                row["issues"].append("No answer passed the agent’s citation format checks.")
        except Exception as exc:
            row["issues"].append(f"Agent failed ({type(exc).__name__})")
        if row["answer"]:
            if progress:
                progress(method, "Checking claims and citations")
            start = perf_counter()
            score(row, judge)
            row["claims"] = judge.llm.claims
            row["evaluation"] = perf_counter()-start
        rows.append(row)
    return dict(account=account, question=question, namespace=store.ns, model=model, provider=provider,
                timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"), rows=rows)
