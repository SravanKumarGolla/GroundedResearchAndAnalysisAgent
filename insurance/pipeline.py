"""Local retrieval and fictional, versioned underwriting rules."""
import io
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).parent
RULES = json.loads((ROOT / "schedule.json").read_text())


def schedule_clause(peril, tier):
    rate, floor, limit = RULES[peril][tier]
    return (f"## {peril} {tier} tier\n"
            f"{peril} {tier} deductible per occurrence is {rate}% of location TIV "
            f"with a minimum of \u0024{floor:,}. The {peril} {tier} sublimit is \u0024{limit:,}.")


def scenario(peril, tier, building, contents, complete, prior):
    if building <= 0 or contents < 0:
        raise ValueError("Check property values.")
    if tier not in RULES[peril]:
        return None, ["Obtain a verified hazard tier"]
    rate, floor, limit = RULES[peril][tier]
    reasons = []
    if not complete:
        reasons.append("Verify missing documents or controls")
    if prior:
        reasons.append("Review prior catastrophe losses")
    tiv = building + contents
    amount = max(floor, (tiv * rate + 99) // 100)
    return {"TIV": tiv, "Deductible": amount, "Sublimit": limit}, reasons


def demo():
    docs = {name: (ROOT / name).read_text(encoding="utf-8-sig")
            for name in ("manual.md", "submission.md", "losses.md")}
    docs["schedule.json v1"] = "\n".join(schedule_clause(p, t) for p in RULES for t in RULES[p])
    return docs


def load_document(name, data):
    if name.lower().endswith(".pdf"):
        pages = PdfReader(io.BytesIO(data)).pages
        if len(pages) > 150:
            raise ValueError("Split PDFs over 150 pages.")
        docs = {f"{name} p.{n}": page.extract_text() for n, page in enumerate(pages, 1)}
    else:
        docs = {name: data.decode("utf-8-sig")}
    if not docs or any(not body.strip() for body in docs.values()):
        raise ValueError("Empty page. Remove blank pages or run OCR first.")
    return docs


STOP = set("a an the at in by is of what which how for on to and or were are was do does with from it our this that much has have about both me show tell".split())


def words(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def split(text, strategy):
    if strategy == "Fixed":
        tokens = text.split()
        for i in range(0, len(tokens), 30):
            yield " ".join(tokens[i:i+36])
            if i + 36 >= len(tokens):
                break
        return
    # Respect explicit clauses. Infer topic changes between unheaded sentences.
    heading = ""
    for section in re.split(r"(?m)(?=^#{1,6} )|\n\s*\n", text.strip()):
        if not section.strip():
            continue
        section = (heading + section).strip()
        heading = ""
        if section.startswith("#") and all(line.startswith("#") for line in section.splitlines()):
            heading = section + "\n"
            continue
        if section.startswith("#") and len(section.split()) <= 60:
            yield section.strip()
            continue
        block = ""
        for sentence in re.split(r"(?<=[.!?])\s+", section.strip()):
            left, right = set(words(block)), set(words(sentence))
            cohesion = len(left & right) / math.sqrt(max(1, len(left)*len(right)))
            if block and (cohesion < .12 or len((block+" "+sentence).split()) > 60):
                yield block
                block = ""
            if len(sentence.split()) > 60:
                yield from split(sentence, "Fixed")
            else:
                block = (block+" "+sentence).strip()
        if block:
            yield block
    if heading:
        yield heading.strip()


@dataclass(frozen=True)
class Chunk:
    source: str
    number: int
    text: str

    @property
    def cite(self):
        return f"{self.source} · §{self.number}"


class TfidfEmbeddings:
    def __init__(self, texts):
        counts = Counter(w for text in texts for w in set(words(text)))
        self.idf = {w: 1 + math.log((len(texts)+1)/(n+1)) for w, n in counts.items()}

    def encode(self, text):
        weights = {w: (1+math.log(n))*self.idf[w]
                   for w, n in Counter(words(text)).items() if w in self.idf}
        norm = math.sqrt(sum(v*v for v in weights.values()))
        return {w: v/norm for w, v in weights.items()}


class VectorStore:
    def __init__(self, docs, strategy):
        self.chunks = [Chunk(name, n, body) for name, text in docs.items()
                       for n, body in enumerate(split(text, strategy), 1)]
        self.model = TfidfEmbeddings([c.text for c in self.chunks])
        self.vectors = [self.model.encode(c.text) for c in self.chunks]

    def search(self, query, rerank=True, k=3):
        q = self.model.encode(query)
        scores = [(sum(v.get(w, 0)*x for w, x in q.items()), c)
                  for c, v in zip(self.chunks, self.vectors)]
        best = sorted((pair for pair in scores if pair[0] > 0),
                      key=lambda pair: -pair[0])[:10]
        if rerank and q:
            def relevance(pair):
                cosine, chunk = pair
                tokens = words(chunk.text)
                coverage = len(set(tokens) & q.keys()) / len(q)
                proximity = max(len(set(tokens[i:i+8]) & q.keys())
                                for i in range(len(tokens))) / len(q)
                return .3*cosine + .35*coverage + .35*proximity
            best.sort(key=relevance, reverse=True)
        return [chunk for _, chunk in best[:k]]
