"""Interactive, account-scoped answer comparison."""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from .quality import compare, risk, suggested_methods
from .synthetic import CASES


def display_run(run):
    st.text(run["question"])
    suggested = suggested_methods(run["rows"])
    if suggested:
        best = next(r for r in run["rows"] if r["method"] in suggested)
        label = "Suggested method" if len(suggested) == 1 else "Tied methods"
        st.success(f"**{label} for this question · {' and '.join(suggested)}**  \n"
                   f"Full faithfulness and citation support · Relevance {best['relevance']:.3f} "
                   f"· Response {best['response']:.3f} s", icon=":material/verified:")
    else:
        st.warning("No method met the requirements for a suggestion. Review the scores and citations below.")
    scores = pd.DataFrame([{
        "Method": ("★ " if r["method"] in suggested else "") + r["method"],
        "Faithfulness": r["faithfulness"], "Relevance": r["relevance"],
        "Citation support": r["support"], "Hallucination check": risk(r),
        "Response (s)": r["response"], "Scoring (s)": r["evaluation"]
    } for r in run["rows"]])
    st.dataframe(scores.round(3), hide_index=True)
    st.caption("Higher scores are better. Missing scores indicate a failed check or an unanswered question. "
               "Flags identify possible grounding problems for human review.")
    times = pd.DataFrame([{"Method": r["method"], "Retrieval": r["retrieval"],
                           "Generation": r["generation"],
                           "Other": max(0, r["response"]-r["generation"]-r["retrieval"])}
                          for r in run["rows"] if r["response"] is not None])
    if not times.empty:
        chart = px.bar(times, y="Method", x=["Retrieval", "Generation", "Other"],
                       orientation="h", color_discrete_sequence=["#138981","#5682CB","#DF9F42"],
                       labels={"value":"Seconds", "variable":"", "Method":""},
                       title="Response time by stage", barmode="stack")
        chart.update_layout(height=285, yaxis_autorange="reversed", legend_orientation="h",
                            margin=dict(l=0,r=15,t=48,b=5))
        chart.update_traces(hovertemplate="%{x:.3f} s<extra></extra>")
        st.plotly_chart(chart, config={"displayModeBar":False})
    st.subheader("Answers side by side")
    names = [r["method"] for r in run["rows"]]
    selected = st.multiselect("Methods to display", names, default=names,
                              key=f"compare-{run['timestamp']}")
    visible = [r for r in run["rows"] if r["method"] in selected]
    if visible:
        for col, row in zip(st.columns(len(visible)), visible):
            with col, st.container(border=True):
                st.markdown(f"**{row['method']}**")
                if row["method"] in suggested:
                    st.badge("Suggested", icon=":material/verified:", color="green")
                st.caption(f"{len(row['queries'])} searches · {len(row['evidence'])} passages")
                st.text(row["answer"] or "No validated answer")
                for issue in row["issues"]:
                    st.warning(issue)
                with st.expander("Claim checks"):
                    for claim in row.get("claims", []):
                        st.markdown("**Supported**" if claim["verdict"] else "**Review claim**")
                        st.text(claim["statement"])
                        st.caption(claim["reason"])
                    if not row.get("claims"):
                        st.caption("No claim judgments available.")
                with st.expander("Citation checks"):
                    for check in row["checks"]:
                        st.markdown(f"**{check['verdict']}**")
                        st.text(check["line"])
                        st.caption(check["reason"])
                    if not row["checks"]:
                        st.caption("No answer lines to verify.")
                with st.expander("Retrieved evidence"):
                    for i, item in enumerate(row["evidence"], 1):
                        st.text(f"[{i}] {item['source']}")
                        st.text(item["text"])
    st.download_button("Download full comparison", json.dumps(run, indent=2, ensure_ascii=False),
                       "answer-comparison.json", "application/json")


def answer_lab():
    st.subheader("Compare answer quality")
    st.write("Compare how four search methods answer the same underwriting question.")
    cases = {c["code"]:c for c in CASES}
    account = st.selectbox("Account / Company", list(cases), format_func=lambda code: cases[code]["name"],
                           key="quality_account")
    question = st.text_area("Evaluation question", cases[account]["question"], max_chars=600,
                            key=f"quality_question_{account}").strip()
    st.caption("Runs four agent searches with follow-ups and RAGAS scoring. Questions, retrieved passages "
               "and answers may be processed by Pinecone and the configured model. Uses quota and can take several minutes.")
    if st.button("Compare answers", type="primary", disabled=not question):
        status = st.empty()
        try:
            st.session_state.quality_run = compare(account, question,
                    lambda method, stage: status.info(f"{method} · {stage}"))
        except Exception as exc:
            st.error(f"Comparison could not start ({type(exc).__name__}). Check the model, Pinecone and RAGAS setup.")
        finally:
            status.empty()
    with st.expander("How to read these results"):
        st.write("A suggested method must have a validated answer, full faithfulness and citation support, "
                 "positive relevance and a measured response time. Highest relevance wins. "
                 "Faster responses break ties at three decimal places. Exact ties share the highlight. "
                 "This applies only to the current question and does not change your search settings.")
        st.write("RAGAS faithfulness estimates how many claims follow from all retrieved passages. "
                 "Relevance compares the original question with one question inferred from the answer. "
                 "Citation support measures the fraction of answer lines supported by the references on that line. "
                 "A line with multiple references is checked against them together.")
        st.write("The configured model also judges its answers. Scores can be wrong. Check flagged lines against "
                 "the source text. A faithfulness score below 1 or a failed citation check triggers review.")
        st.write("Retrieval includes embeddings, searches and reranking. Generation includes every model call, "
                 "including requests for more evidence. Other time covers agent setup and orchestration. "
                 "Response time excludes scoring and the initial database connection. Model warm-up can affect comparisons.")
    run = st.session_state.get("quality_run")
    baseline = Path(__file__).with_name("answer-example.json")
    stored = False
    if not run and baseline.exists():
        run = json.loads(baseline.read_text(encoding="utf-8"))
        stored = True
    if run and run["account"] == account and run["question"] == question:
        st.caption("Saved example · No live requests" if stored else "Latest completed comparison in this session")
        display_run(run)
