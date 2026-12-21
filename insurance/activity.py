"""Transient proposal activity. Only the completed rows are saved with the review."""
from html import escape
from time import perf_counter

import streamlit as st

STEPS = {
    "read": "Proposal analysis",
    "risk": "Risk & compliance",
    "missing": "Missing information",
    "rules": "Underwriting guidelines",
    "cases": "Similar accounts",
    "follow": "Agent follow-up",
    "insights": "AI insights",
}

STYLE = """
<style>
.air-activity {font-size:.88rem;line-height:1.35}
.air-activity .track {height:4px;border-radius:4px;background:#84949430;margin-bottom:.55rem}
.air-activity .track div {height:100%;background:#16ad9e;border-radius:4px}
.air-activity .step {display:grid;grid-template-columns:1rem minmax(0,1fr) minmax(0,1.35fr) 3.2rem;
  gap:.5rem;align-items:center;padding:.29rem .45rem;border-radius:.4rem}
.air-activity .step span:last-child {text-align:right;font-variant-numeric:tabular-nums}
.air-activity .pending,.air-activity .skipped {opacity:.68}
.air-activity .running {background:#14b8a61a;font-weight:600}
.air-activity .running i {height:.83rem;width:.83rem;border:2px solid #14b8a644;
  border-top-color:#0eac9d;border-radius:50%;animation:air-turn .8s linear infinite}
.air-activity i {font-style:normal;font-weight:700;text-align:center}
.air-activity .done i {color:#13966e}
.air-activity .warning i {color:#c77a12}
@keyframes air-turn {to {transform:rotate(360deg)}}
@media (prefers-reduced-motion:reduce) {.air-activity .running i {animation:none}}
</style>
"""


def markup(rows):
    symbols = {"done": "✓", "warning": "!", "pending": "○", "running": "", "skipped": "–"}
    completed = sum(row["state"] not in ("running", "pending") for row in rows.values())
    lines = [STYLE, '<div class="air-activity" aria-live="polite">',
             f'<div class="track"><div style="width:{100*completed/len(rows):.2f}%"></div></div>']
    for key, row in rows.items():
        state = row["state"]
        seconds = row.get("seconds")
        timing = "" if seconds is None else ("&lt;0.1s" if seconds < .1 else f"{seconds:.1f}s")
        lines.append(f'<div class="step {state}"><i aria-label="{state}">{symbols[state]}</i>'
                     f'<span>{STEPS[key]}</span><span>{escape(row["detail"])}</span>'
                     f'<span>{timing}</span></div>')
    return "".join(lines) + "</div>"


class Activity:
    def __init__(self, slot):
        self.slot = slot
        self.started = perf_counter()
        self.starts = {}
        self.rows = {key: dict(state="pending", detail="Pending") for key in STEPS}

    def update(self, key, detail, state="running"):
        now = perf_counter()
        if state == "running":
            self.starts.setdefault(key, now)
        row = dict(state=state, detail=detail)
        if state != "running" and key in self.starts:
            row["seconds"] = now - self.starts[key]
        self.rows[key] = row
        self.slot.html(markup(self.rows))

    def read(self, count):
        self.update("read", f"{count} page" + ("s" if count != 1 else ""), "done")
        self.update("risk", "Checking terms")

    def finish(self, result):
        trace = result["research"]["trace"]
        counts = {name: count for name, _, count in trace}
        accounts = counts.get("Comparable reviews", 0)
        parts = ["Analysis complete", f"{len(result['research']['rules'])} guidelines",
                 f"{accounts} account" + ("s" if accounts != 1 else "")]
        if any("follow-up" in name for name in counts):
            parts.append("1 follow-up")
        parts.append(f"{perf_counter()-self.started:.1f}s")
        return " · ".join(parts), self.rows


def summary(result):
    title, rows = result["activity"]
    with st.expander(title):
        st.html(markup(rows))
