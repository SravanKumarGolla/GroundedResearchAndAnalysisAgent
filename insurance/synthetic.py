"""Original training scenario. Only these project fixtures are eligible for indexing."""
import hashlib
import json
import io
from zipfile import ZipFile, ZIP_DEFLATED
from pathlib import Path

from .pipeline import split

ROOT = Path(__file__).parent
CACHE = ROOT / ".synthetic"
LIBRARY = ROOT / "library"
CASES = json.loads((LIBRARY / "catalog.json").read_text(encoding="utf-8"))
TYPES = {"SUB": "Submission", "CLM": "Claims", "ENG": "Inspection",
         "POL": "Draft terms", "UW": "Underwriting"}


def documents(account=None, *, search=False):
    docs = {}
    for case in CASES:
        code = case["code"]
        if account and account != code:
            continue
        for kind, label in TYPES.items():
            key = f"{code}-{kind}"
            body = (LIBRARY / code / f"{key}.md").read_text(encoding="utf-8")
            header, sections = body.split("\n\n", 1)
            date = header.split(" · ")[1]
            title = f"{key} · {case['name']} · {label} · {date} · Fictional"
            docs[title] = sections if search else body
    return docs


def archive():
    stream = io.BytesIO()
    with ZipFile(stream, "w", compression=ZIP_DEFLATED) as bundle:
        bundle.write(LIBRARY / "catalog.json", "catalog.json")
        for title, body in documents().items():
            key = title.split()[0]
            account = key.rsplit("-", 1)[0]
            bundle.writestr(f"{account}/{key}.md", body)
    return stream.getvalue()


def packet():
    return [
        dict(title=title, account=title.split()[0].rsplit("-", 1)[0], number=i, text=chunk,
             sha256=hashlib.sha256(body.encode()).hexdigest())
        for title, body in documents().items()
        for i, chunk in enumerate(split(body.split("\n\n", 1)[1], "Semantic"), 1)
    ]
