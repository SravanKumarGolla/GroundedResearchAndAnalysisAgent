"""Views over verified case facts and the current search snapshot."""
import pandas as pd
import plotly.express as px
import streamlit as st

from .decisions import CHOICES, assess, focus, history, money, save, scenario
from .report import report
from .synthetic import CASES

COLORS = ["#138981", "#E89445", "#5287CE"]


def chart(frame, category, fields, title):
    fig = px.bar(frame, y=category, x=fields, orientation="h", color_discrete_sequence=COLORS,
                 labels={"variable": "", "value": "USD", category: ""}, title=title)
    fig.update_layout(height=max(225, 42*len(frame)+110), margin=dict(t=55, l=0, r=15, b=0),
                      xaxis_tickprefix="$", xaxis_title=None, legend_orientation="h",
                      showlegend=len(fields)>1, yaxis_autorange="reversed")
    fig.update_traces(hovertemplate="%{y} · $%{x:,.0f}<extra></extra>")
    st.plotly_chart(fig, config={"displayModeBar": False})


def metrics(items):
    for col, (label, value) in zip(st.columns(len(items)), items):
        col.metric(label, value)


def inspect(row):
    st.caption(f"{row['code']}-ENG · Inspection and follow-up")
    st.text(row["findings"])
    st.text(row["action"])
    st.caption(f"{row['code']}-POL · Special conditions")
    st.text(row["terms"])


def simulate(row):
    st.caption("Illustration only. These changes do not modify the draft or the saved decision.")
    key = row["code"]
    left, right = st.columns(2)
    rate = left.slider("Deductible rate (%)", 1, 10, row["rate"], key="rate"+key)
    requested = right.number_input("Target limit ($)", min_value=1, step=25000,
                                   value=row["requested"] or row["limit"], key="limit"+key)
    complete = st.checkbox("Assume inspection actions are complete", key="done"+key)
    amount, notes = scenario(row, rate, requested, complete)
    metrics([("Draft deductible", money(row["deductible"])), ("Scenario deductible", money(amount)),
             ("Limit above draft", money(max(0, requested-row["limit"])))])
    for note in notes:
        st.text(note)


def account_panel(snapshot):
    row = snapshot["row"]
    code = row["code"]
    view = focus(snapshot["question"])
    st.subheader(f"{row['name']} · Renewal review")
    st.caption(f"{row['peril']} · Primary peril only · Figures checked against all five account documents")
    metrics([("Declared property", money(row["tiv"])), ("Draft deductible", money(row["deductible"])),
             ("Selected loss incurred", money(row["incurred"])), ("Recommendation", row["recommendation"])])
    with st.container(border=True):
        st.markdown(f"**{row['status']}** · {code}-UW")
        for flag in row["flags"]:
            st.text(flag)
        st.text(row["rationale"])
        st.caption("The review suggests referral for open reserves, unresolved reviews or excess limit requests. "
                   "Otherwise it suggests approval. The underwriter makes the decision.")
    views = ["Decision", "Terms", "Claims", "Readiness"]
    active = st.radio("Review focus", views, index=views.index(view), horizontal=True,
                      key="focus-"+snapshot["id"])
    if active in ("Decision", "Terms"):
        l, r = st.columns([3, 2])
        with l:
            values = {"Building": row["building"], "Contents": row["contents"]}
            if row["requested"]:
                values["Requested limit"] = row["requested"]
            values["Draft limit"] = row["limit"]
            chart(pd.DataFrame(values.items(), columns=["Item", "Amount"]), "Item", ["Amount"],
                  "Property values and coverage limits")
        with r:
            st.markdown("**Deductible calculation**")
            st.text(f"{money(row['building'])} building + {money(row['contents'])} contents")
            st.text(f"{money(row['tiv'])} × {row['rate']}% = {money(row['tiv']*row['rate']//100)}")
            st.text(f"Minimum {money(row['floor'])} · Apply {money(row['deductible'])}")
            st.caption(f"{code}-SUB · {code}-POL · Per occurrence")
            if not row["requested"]:
                st.caption("No numeric limit request identified.")
        if active == "Terms":
            st.text(row["terms"])
    if active in ("Decision", "Claims"):
        metrics([("Paid", money(row["paid"])), ("Outstanding reserve", money(row["reserve"])),
                 ("Total incurred", money(row["incurred"]))])
        st.caption(f"{code}-CLM · {row['claim']} · Selected event only")
        if active == "Claims":
            chart(pd.DataFrame([{"Event":code, "Paid":row["paid"], "Reserve":row["reserve"]}]),
                  "Event", ["Paid","Reserve"], "Incurred loss breakdown")
            st.text(row["loss"])
    if active in ("Decision", "Readiness"):
        inspect(row)
    with st.expander("Compare a what-if scenario"):
        simulate(row)


def decision_form(snapshot):
    code = snapshot["row"]["code"]
    recommendation = snapshot["row"]["recommendation"]
    st.subheader("Underwriter’s final decision")
    st.caption("Saved locally with this question, evidence and recommendation. No policy is issued.")
    with st.form("decision-"+snapshot["id"], clear_on_submit=False):
        choice = st.radio("Decision", CHOICES, index=None, horizontal=True)
        reviewer = st.text_input("Reviewer", max_chars=80)
        rationale = st.text_area("Rationale, conditions or reason for override", max_chars=2000)
        if st.form_submit_button("Save decision", type="primary"):
            try:
                save(snapshot, choice, reviewer, rationale)
                st.success("Decision saved to the review history.")
            except ValueError as exc:
                st.warning(str(exc))
    matching = next((r for r in history(code) if r["snapshot"]["id"] == snapshot["id"]), None)
    if matching:
        st.text(f"Recorded decision · {matching['choice']} · {matching['reviewer']} · {matching['time']}")
        if matching["choice"] != recommendation:
            st.caption("The recorded decision overrides the recommendation.")
    st.download_button("Download underwriting report", report(snapshot, matching),
                       f"{code}-review.pdf", "application/pdf")


def portfolio(question):
    rows = []
    for case in CASES:
        try:
            rows.append(assess(case))
        except (KeyError, ValueError, OSError, StopIteration):
            st.warning(f"{case['code']} · Insufficient evidence. Excluded from totals.")
    if not rows:
        return
    latest = {}
    for rec in history():
        latest.setdefault(rec["snapshot"]["row"]["code"], rec["choice"])
    df = pd.DataFrame([{"Account":r["name"], "Peril":r["peril"], "Property":r["tiv"],
                        "Paid":r["paid"], "Reserve":r["reserve"], "Incurred":r["incurred"],
                        "Review":r["status"], "Decision":latest.get(r["code"], "Pending")} for r in rows])
    st.subheader("Portfolio overview")
    st.caption("All verified account files · One selected claim per account · USD")
    metrics([("Accounts",len(df)), ("Declared property",money(df.Property.sum())),
             ("Open claims",sum(r["claim"]=="Open" for r in rows)), ("Reserves",money(df.Reserve.sum()))])
    claims = focus(question)=="Claims"
    chart(df.sort_values("Incurred" if claims else "Property", ascending=False), "Account",
          ["Paid","Reserve"] if claims else ["Property"], "Selected losses" if claims else "Declared property")
    st.dataframe(df, hide_index=True)
    st.download_button("Download portfolio figures",df.to_csv(index=False),"portfolio.csv","text/csv")


def history_panel(account=None):
    records = history(account)
    if not records:
        st.caption("No decisions recorded for this selection.")
        return
    by_id = {r["id"]:r for r in records}
    def label(i):
        rec = by_id[i]
        return f"#{i} · {rec['snapshot']['row']['name']} · {rec['choice']} · {rec['time']}"
    rec = by_id[st.selectbox("Saved reviews", list(by_id), format_func=label)]
    snap = rec["snapshot"]
    st.text(f"Reviewer · {rec['reviewer']}   |   Recommendation · {snap['row']['recommendation']}")
    st.text(snap["question"])
    st.text(rec["rationale"])
    st.download_button("Download saved review", report(snap, rec), f"review-{rec['id']}.pdf","application/pdf")
