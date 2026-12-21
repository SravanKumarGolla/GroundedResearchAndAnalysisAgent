"""Shared evaluation charts for the lab and navigation page."""
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from .evaluate import evaluate


def show_evaluation():
    from .quality_view import answer_lab
    quality, retrieval = st.tabs(["Answer quality & speed", "Retrieval benchmarks"])
    with quality:
        answer_lab()
    with retrieval:
        retrieval_study()


def retrieval_study():
    st.subheader("Which search finds the supporting clause?")
    st.caption("21 labeled questions on the sample packet only. A hit requires the correct source "
               "and full answer span in one chunk. MRR@3 averages reciprocal ranks, counting misses as zero.")
    summary, details = evaluate()
    table = pd.DataFrame(summary)
    st.dataframe(table.round(3), hide_index=True)
    st.bar_chart(table.set_axis(["Fixed", "Fixed + rerank", "Semantic", "Semantic + rerank"])[["Hit@1", "Hit@3"]], stack=False)
    st.write("Reranking moved the wildfire roof controls from second to first with fixed chunks. "
             "The TIV definition missed the top three in all four runs.")
    cases = pd.DataFrame(details)
    query = st.selectbox("Inspect a question · rank 0 means missed", cases["query"].unique())
    subset = cases[cases["query"] == query]
    st.text("Expected evidence · " + subset.iloc[0]["evidence"])
    st.dataframe(subset[["strategy", "rerank", "rank", "results"]], hide_index=True)
    st.download_button("Download all 84 results", cases.to_csv(index=False), "retrieval.csv", "text/csv")

    st.subheader("Retrieval Strategy Performance — Pinecone")
    st.caption("Compare four methods on the same ten account questions. Each run uses 40 searches "
               "and ten reranking requests against your Pinecone quota. Rank zero indicates a miss.")
    if st.button("Run renewal benchmark"):
        from insurance.benchmark import benchmark
        with st.spinner("Checking the ten renewal files…"):
            try:
                st.session_state.renewal_results = benchmark()
            except Exception as exc:
                st.error(f"Benchmark failed ({type(exc).__name__}). Check access and quota.")
    baseline = Path(__file__).parent / "renewal-results.csv"
    if "renewal_results" in st.session_state or baseline.exists():
        if "renewal_results" in st.session_state:
            st.caption("Results from the latest successful run in this session.")
            results = pd.DataFrame(st.session_state.renewal_results)
        else:
            st.caption("Saved results from the ten-account benchmark. No new searches have run.")
            results = pd.read_csv(baseline)
        renewal_comparison(results)
        st.download_button("Download renewal results", results.to_csv(index=False), "renewals.csv", "text/csv")


def renewal_comparison(results):
    scores = results.groupby("Method")[["Hit@1", "Hit@3", "MRR@3"]].mean()
    # Compare before display rounding, allowing for floating-point summation noise.
    best = scores["MRR@3"].max()
    winners = scores.index[(scores["MRR@3"] - best).abs() < 1e-12].tolist() if best else []
    hits = results.groupby("Method")["Hit@3"].sum()
    spread = results.groupby(["Account", "Question"], sort=False)["Rank"].nunique()
    count = len(spread)
    top_three = (f"{int(hits.iloc[0])}/{count} questions per method" if hits.nunique() == 1
                 else f"{int(hits.sum())}/{len(results)} across all methods")
    cards = [
        ("🏆 Best Retrieval Method", " · ".join(winners) or "No hits", f"MRR@3 · {best:.3f}"),
        ("🎯 Top-3 Evidence Retrieval", f"{results['Hit@3'].mean():.0%}", top_three),
        ("📊 Total Evaluations", str(len(results)), f"{len(scores)} methods × {count} questions"),
    ]
    for col, (title, value, detail) in zip(st.columns(3), cards):
        with col.container(border=True):
            st.markdown(f"**{title}**")
            st.markdown(f"### {value}")
            st.caption(detail)

    rows = []
    for method, row in scores.iterrows():
        winner = method in winners
        label = ("★ " if winner else "") + escape(method)
        rows.append(f'<tr class="{"best" if winner else ""}"><th scope="row">{label}</th>'
                    f'<td>{row["Hit@1"]:.0%}</td><td>{row["Hit@3"]:.0%}</td>'
                    f'<td>{row["MRR@3"]:.3f}</td></tr>')
    st.html("""
        <style>
        .air-benchmark {overflow-x:auto;border:1px solid #83959d55;border-radius:10px}
        .air-benchmark table {width:100%;border-collapse:collapse;font-size:.94rem}
        .air-benchmark :is(th,td) {padding:.65rem 1rem;text-align:right;white-space:nowrap;
            font-variant-numeric:tabular-nums;border:0;border-bottom:1px solid #83959d33}
        .air-benchmark th:first-child {text-align:left}
        .air-benchmark thead {background:#83959d14}
        .air-benchmark tbody th {font-weight:500}
        .air-benchmark .best {background:#16a34a26;box-shadow:inset 4px 0 #16a34a}
        .air-benchmark .best :is(th,td) {font-weight:700}
        </style>
        <div class="air-benchmark"><table aria-label="Retrieval method scores">
        <thead><tr><th>Method</th><th>Hit@1</th><th>Hit@3</th><th>MRR@3</th></tr></thead>
        <tbody>""" + "".join(rows) + "</tbody></table></div>")
    st.caption("★ Highest MRR@3. Methods score higher when the expected evidence appears earlier.")
    st.bar_chart(scores, stack=False)

    # Start with a question where the methods differ, if available.
    options = {" · ".join(pair): pair for pair in spread.index}
    selected = st.selectbox("Compare methods by renewal question", list(options),
                            index=int(spread.argmax()))
    account, question = options[selected]
    subset = results[(results["Account"] == account) & (results["Question"] == question)]
    target = subset.iloc[0]
    st.text(f"Expected evidence · {target['Target']} · {target['Evidence']}")
    comparison = subset[["Method", "Rank", "MRR@3"]].copy()
    comparison["Rank"] = comparison["Rank"].map(lambda rank: f"Rank {rank}" if rank else "Missed top 3")
    st.dataframe(comparison.rename(columns={"MRR@3": "Reciprocal rank"}).round(3), hide_index=True)
