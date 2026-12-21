"""Fictional packet ingestion and hybrid retrieval. python -m insurance.cloud index"""
import argparse
import hashlib
import json
import math
import os
import re
import time
from collections import Counter

from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec

from .pipeline import Chunk, ROOT, RULES, schedule_clause
from .synthetic import CACHE, packet

MODEL = "llama-text-embed-v2"
DIM = 1024
STATE = CACHE / "active.json"
GUIDES = CACHE / "guides.json"
MODES = ("Hybrid", "Dense", "BM25")


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def fit(rows):
    counts = Counter()
    lengths = []
    for row in rows:
        terms = tokens(row["text"])
        counts.update(set(terms))
        lengths.append(len(terms))
    n = len(rows)
    return {"avg": sum(lengths)/n, "vocab": {
        term: [i, math.log(1+(n-df+.5)/(df+.5))]
        for i, (term, df) in enumerate(sorted(counts.items()))}}


def sparse(text, stats, query=False):
    # BM25 document saturation and length normalization, IDF on query side.
    terms = tokens(text)
    k1, b = 1.5, .75
    norm = k1 * (1-b+b*len(terms)/stats["avg"])
    weights = {}
    for term, tf in Counter(terms).items():
        if term in stats["vocab"]:
            i, idf = stats["vocab"][term]
            weights[i] = idf if query else tf*(k1+1)/(tf+norm)
    ids = sorted(weights)
    return {"indices": ids, "values": [weights[i] for i in ids]}


def embed(pc, texts, kind):
    response = pc.inference.embed(model=MODEL, inputs=texts, parameters={
        "input_type": kind, "dimension": DIM, "truncate": "END"})
    return [item.values for item in response]


def connect():
    load_dotenv()
    return Pinecone(), os.getenv("PINECONE_PREFIX", "property-rag")


def indexes(pc, prefix, create=False):
    result = []
    for suffix, metric, kind in (("dense", "cosine", "dense"), ("bm25", "dotproduct", "sparse")):
        name = f"{prefix}-{suffix}"
        if create and not pc.has_index(name):
            pc.create_index(name=name, vector_type=kind, metric=metric,
                            dimension=DIM if kind == "dense" else None,
                            spec=ServerlessSpec(cloud="aws", region="us-east-1"), timeout=120)
        desc = pc.describe_index(name)
        if desc.metric != metric or desc.vector_type != kind or (suffix == "dense" and desc.dimension != DIM):
            raise ValueError(f"Incompatible index {name}. Use another PINECONE_PREFIX.")
        result.append(pc.Index(host=desc.host))
    return result


def guidelines():
    rows = []
    for line in (ROOT / "manual.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            peril = line.split()[1]
        elif line.startswith("## "):
            title = line[3:]
        elif line.strip():
            rows.append(dict(title=title, peril=peril, tier="Any", number=1, text=line))
    for peril, tiers in RULES.items():
        for tier in tiers:
            rows.append(dict(title=f"{peril} {tier} schedule", peril=peril, tier=tier,
                             number=1, text=schedule_clause(peril, tier).splitlines()[1]))
    return rows


def ingest(guides=False):
    rows = guidelines() if guides else packet()
    destination = GUIDES if guides else STATE
    stats = fit(rows)
    version = hashlib.sha256(json.dumps([MODEL, DIM, rows, stats], sort_keys=True).encode()).hexdigest()
    ns = ("guides-v1-" if guides else "synthetic-v2-") + version[:16]
    CACHE.mkdir(exist_ok=True)
    pc, prefix = connect()
    dense, lexical = indexes(pc, prefix, create=True)
    for start in range(0, len(rows), 32):
        group = rows[start:start+32]
        vectors = embed(pc, [r["title"]+" — "+r["text"] for r in group], "passage")
        records = [{"id": str(start+i), "metadata": row} for i, row in enumerate(group)]
        dense.upsert(namespace=ns, vectors=[dict(r, values=v) for r, v in zip(records, vectors, strict=True)])
        lexical.upsert(namespace=ns, vectors=[dict(r, sparse_values=sparse(r["metadata"]["text"], stats))
                                              for r in records])
    for _ in range(30):
        counts = [idx.describe_index_stats().namespaces.get(ns, {}).get("vector_count", 0)
                  for idx in (dense, lexical)]
        if counts == [len(rows)]*2:
            break
        time.sleep(2)
    else:
        raise RuntimeError(f"Index counts not confirmed: {counts}")
    tmp = destination.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(stats=stats, namespace=ns, prefix=prefix, count=len(rows))))
    tmp.replace(destination)
    print(prefix, ns, counts)


def fuse(rankings):
    scores, records = Counter(), {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item.id] += 1/(60+rank)
            records[item.id] = item
    return [records[key] for key, _ in scores.most_common()]


class CloudSearch:
    def __init__(self, mode="Hybrid", account=None, *, guides=False):
        if mode not in MODES:
            raise ValueError("Unknown retrieval mode")
        state = json.loads((GUIDES if guides else STATE).read_text())
        self.account = account
        if not state["namespace"].startswith("guides-v1-" if guides else "synthetic-v2-"):
            raise ValueError("Rebuild the fictional packet first.")
        self.stats, self.ns, self.mode = state["stats"], state["namespace"], mode
        self.pc, prefix = connect()
        if prefix != state["prefix"]:
            raise ValueError("Rebuild this prefix first.")
        self.dense, self.lexical = indexes(self.pc, prefix)

    def search(self, query, rerank=False, k=5, *, filters=None):
        args = dict(namespace=self.ns, top_k=max(12, k), include_metadata=True)
        if self.account:
            args["filter"] = {"account": {"$eq": self.account}}
        elif filters:
            args["filter"] = filters
        ranks = []
        if self.mode != "BM25":
            vector = embed(self.pc, [query], "query")[0]
            ranks.append(self.dense.query(vector=vector, **args).matches)
        if self.mode != "Dense":
            weights = sparse(query, self.stats, query=True)
            if weights["indices"]:
                ranks.append(self.lexical.query(sparse_vector=weights, **args).matches)
        hits = fuse(ranks)
        if rerank and hits:
            ranked = self.pc.inference.rerank(model="bge-reranker-v2-m3", query=query,
                     documents=[h.metadata["text"] for h in hits], top_n=min(k, len(hits)),
                     return_documents=False, parameters={"truncate": "END"})
            hits = [hits[item.index] for item in ranked.data]
        return [Chunk(m["title"], int(m["number"]), m["text"])
                for m in (hit.metadata for hit in hits[:k])]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["index", "guides", "search"])
    parser.add_argument("--question", default="What is the illustrative flood deductible for Harbor Works?")
    parser.add_argument("--mode", choices=MODES, default="Hybrid")
    parser.add_argument("--rerank", action="store_true")
    args = parser.parse_args()
    if args.action in ("index", "guides"):
        ingest(guides=args.action == "guides")
    else:
        for hit in CloudSearch(args.mode).search(args.question, args.rerank):
            print(hit.cite, json.dumps(hit.text[:100]))
