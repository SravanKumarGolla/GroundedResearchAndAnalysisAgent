"""Deterministic checks for the structured renewal library and local review log."""
import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .synthetic import documents

DATABASE = Path(__file__).parent / ".reviews" / "decisions.sqlite3"
CHOICES = ("Approve", "Approve with conditions", "Refer", "Decline")


def money(value):
    return f"\u0024{value:,}" if value is not None else "Insufficient evidence"


def focus(question):
    for view, pattern in [
        ("Decision", r"approv|declin|refer|decision|sign.off"),
        ("Claims", r"claim|reserv|paid|incurred|loss history|settle|payment"),
        ("Terms", r"deductible|retention|limit|minimum|coverage|exposur|value"),
        ("Readiness", r"document|evidence|mitigat|inspect|pending|outstanding|roof|test|repair|missing|control"),
    ]:
        if re.search(pattern, question, re.I):
            return view
    return "Decision"


def assess(case):
    """Require consistent figures across the submission, draft and review."""
    docs = documents(case["code"], search=True)
    parts = {}
    for title, text in docs.items():
        kind = title.split()[0].rsplit("-", 1)[1]
        parts[kind] = dict(re.findall(r"^## ([^\n]+)\n([^\n]+)", text, re.M))

    def amounts(text, count):
        values = [int(v.replace(",", "")) for v in re.findall(r"\$([\d,]+)\b", text)]
        if len(values) != count:
            raise ValueError("Incomplete financial evidence")
        return values

    peril = case["peril"]
    building, contents, tiv, income = amounts(parts["SUB"]["Statement of values"], 4)
    draft = parts["POL"][peril+" deductible"]
    deductible, basis, floor = amounts(draft, 3)
    rate, = map(int, re.findall(r"(\d+)%", draft))
    limit, = amounts(parts["POL"][peril+" limit and income delay"], 1)
    financial = parts["CLM"]["Financial position"]
    paid, reserve, incurred = amounts(financial, 3)
    status = parts["UW"]["Decision record"].split(".")[0]
    calc = parts["UW"]["Retention calculation"]
    raw = tiv * rate // 100
    if not (building+contents == tiv == basis and max(raw, floor) == deductible
            and amounts(calc, 4) == [tiv, raw, floor, deductible]
            and re.findall(r"(\d+)%", calc) == [str(rate)]
            and paid+reserve == incurred and status == case["status"]):
        raise ValueError("Conflicting figures or status")
    request = parts["SUB"]["Renewal request"]
    match = re.search(r"limit of \$([\d,]+)( million)?", request)
    requested = int(match[1].replace(",", ""))*(1000000 if match[2] else 1) if match else None
    flags = []
    if requested and requested > limit:
        flags.append(f"Requested limit exceeds draft by {money(requested-limit)} (SUB / POL).")
    if reserve:
        flags.append(f"Outstanding claim reserve of {money(reserve)} (CLM).")
    if status != "Ready for sign-off":
        flags.append(f"{status} (UW).")
    return dict(**case, building=building, contents=contents, tiv=tiv, income=income,
                deductible=deductible, rate=rate, floor=floor, limit=limit, requested=requested,
                paid=paid, reserve=reserve, incurred=incurred, claim=financial.split()[0],
                recommendation="Refer" if flags else "Approve", flags=flags,
                rationale=parts["UW"]["Rationale and next action"],
                findings=next(v for k, v in parts["ENG"].items()
                              if k not in ("Site visit", "Corrective action and follow-up")),
                action=parts["ENG"]["Corrective action and follow-up"],
                terms=parts["POL"]["Special conditions"], loss=parts["CLM"]["Adjuster note"])


def scenario(row, rate, requested, completed):
    amount = max(row["floor"], row["tiv"] * rate // 100)
    notes = []
    if requested > row["limit"]:
        notes.append(f"Limit exception of {money(requested-row['limit'])} still requires review.")
    if row["reserve"]:
        notes.append("The open reserve still requires claims review.")
    if completed:
        notes.append("Inspection actions assumed complete. Verify supporting records before sign-off.")
    else:
        notes.append(row["action"])
    if row["status"] != "Ready for sign-off":
        notes.append("Recorded review remains open until a reviewer clears it.")
    return amount, notes


def save(snapshot, choice, reviewer, rationale, path=None):
    if choice not in CHOICES or not reviewer.strip() or not rationale.strip():
        raise ValueError("Select a decision and enter a reviewer and rationale.")
    path = path or DATABASE
    path.parent.mkdir(parents=True, exist_ok=True)
    record = dict(snapshot=snapshot, choice=choice, reviewer=reviewer.strip(),
                  rationale=rationale.strip(), time=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY, account TEXT, record TEXT)")
        db.execute("INSERT INTO reviews(account, record) VALUES (?, ?)",
                   (snapshot["row"]["code"], json.dumps(record)))


def history(account=None, path=None):
    path = path or DATABASE
    if not path.exists():
        return []
    with closing(sqlite3.connect(path)) as db:
        result = db.execute("SELECT id, record FROM reviews WHERE (? IS NULL OR account=?) ORDER BY id DESC",
                            (account, account))
        return [dict(id=i, **json.loads(record)) for i, record in result]
