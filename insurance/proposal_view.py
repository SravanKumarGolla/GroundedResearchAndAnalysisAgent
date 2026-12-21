"""Session-only intake for new commercial property business."""
from hashlib import sha256
from pathlib import Path

import streamlit as st

from .activity import Activity, summary
from .decisions import money
from .proposal import broker_questions, review
from .proposal_research import investigate, locate_missing


def analyze(name, data, peril, shared, activity):
    update = activity.update
    update("read", "Reading document")
    try:
        result = review(name, data, peril, on_read=activity.read)
    except Exception:
        return
    tier = result["tier"] if result["rate"] is not None else "Unverified"
    count = len(result["issues"])
    update("risk", f"{tier} {peril} · {count} open", "done")
    missing = [r for r in result["issues"] if r["Proposal evidence"] == "Missing"]
    if missing:
        update("missing", "Checking proposal text")
        locate_missing(result)
        found = sum(r["Proposal evidence"].startswith("Verify p.") for r in missing)
        update("missing", f"{found} of {len(missing)} located · Verify", "warning")
    else:
        update("missing", "All fields present", "skipped")
    investigate(result, online=shared, progress=update)
    update("insights", "Drafting broker questions")
    try:
        questions = broker_questions(result)
    except Exception:
        questions = []
    if questions:
        update("insights", result["decision"], "done")
    else:
        update("insights", "AI unavailable · Rules only", "warning")
    result["activity"] = activity.finish(result)
    return result, questions


def proposal_panel():
    st.html('<div class="renewal-purpose">Check a new submission against <strong>deductible '
            'requirements</strong>, coverage limits and risk controls before sign-off.</div>')
    left, right = st.columns(2)
    peril = left.selectbox("Primary peril", ["Flood", "Wildfire"], key="proposal_peril")
    source = right.selectbox("Proposal source", ["Upload proposal", "Try sample proposal"], key="proposal_source")
    sample = Path(__file__).parent / "samples" / f"{peril}-proposal.pdf"
    st.download_button(f"Download {peril.lower()} proposal template", sample.read_bytes(),
                       sample.name, "application/pdf", on_click="ignore")
    if source == "Upload proposal":
        upload = st.file_uploader("Account proposal", type=["pdf", "txt"], key="new_submission")
        data, name = (upload.getvalue(), upload.name) if upload else (b"", "")
    else:
        data, name = sample.read_bytes(), sample.name
        st.caption(f"Selected training example · {name}")
    st.caption("Use training data only. Follow the sample labels with one field per line. "
               "One location, whole USD, searchable PDF or UTF-8 text up to 5 MB. "
               "Local AI can look for missing fields in the proposal. Only standard risk categories "
               "and library content are used for shared searches.")
    shared = st.checkbox("Search the shared underwriting library for guidelines and comparable cases",
                         value=True, key="new_proposal_shared")
    identity = (source, peril, name, sha256(data).digest(), shared)
    if st.session_state.get("proposal_identity") != identity:
        st.session_state.pop("proposal_result", None)
        st.session_state.proposal_identity = identity
    if st.button("Generate AI Insights", type="primary", disabled=not data):
        st.session_state.pop("proposal_result", None)
        if len(data) > 5 * 1024 * 1024:
            st.error("Choose a document up to 5 MB.")
            return
        panel = st.empty()
        try:
            with panel.container(border=True):
                with st.spinner("AI underwriting analysis", show_time=True):
                    assessment = analyze(name, data, peril, shared, Activity(st.empty()))
        except Exception:
            panel.error("Analysis stopped. Check the underwriting library and try again.")
            return
        if not assessment:
            panel.error("Could not read the submission. Use an unlocked, searchable PDF without blank "
                        "pages or UTF-8 text. Run OCR on scanned pages first.")
            return
        panel.empty()
        st.session_state.proposal_result = assessment
        st.session_state.pop("proposal_disposition", None)
    if "proposal_result" in st.session_state:
        show_review(*st.session_state.proposal_result)


def show_review(result, questions):
    summary(result)
    st.subheader("Proposal assessment")
    st.text(result["applicant"] or "Applicant requires confirmation")
    issues = result["issues"]
    if result["decision"] == "Defer":
        st.warning(f"**Defer** · {len(issues)} outstanding checks. Resolve these before approval."
                   if issues else "**Defer** · Verify missing guideline references before approval.")
    else:
        st.success("**Recommend approval** · All scheduled checks passed on the declared information.")
    research = result["research"]
    if any(method == "Local library" for _, method, _ in research["trace"]):
        st.info("Local library used. Expand the analysis summary for details.")
    st.caption("Training rules only. An underwriter must verify the declarations, supporting "
               "records and any conflicting narrative before approving terms. No coverage is bound.")
    cols = st.columns(4)
    gap = result["gap"]
    for col, label, value in zip(cols, ["Proposed deductible", "Fixed minimum", "Required deductible", "Shortfall"],
                                 [result["requested"], result["floor"], result["minimum"], gap]):
        col.metric(label, money(value) if value is not None else "Unverified")
    if result["terms"]:
        terms = result["terms"]
        source = next(row["Source"] for row in result["checks"] if row["Check"] == "Requested deductible")
        st.caption(f"{source} · Deductible schedule")
        st.text(f"{result['peril']} · {result['tier']}   |   {result['rate']}% of {money(terms['TIV'])} "
                f"(building + contents) or {money(result['floor'])}, whichever is higher. "
                "Business income is excluded.")
        if gap:
            st.warning(f"Below minimum by {money(gap)}. Obtain agreement to revised terms before proceeding.")
        elif gap == 0:
            st.success("The proposed deductible meets the minimum.")
    else:
        st.info("Confirm the location, peril, verified tier and property values to calculate the deductible.")
    if issues:
        st.markdown("#### Outstanding requirements")
        if any(row["Proposal evidence"].startswith("Verify p.") for row in issues):
            st.caption("Entries marked Verify are suggested passages. Confirm them in a corrected submission.")
        st.dataframe([{k: row[k] for k in ("Check", "Proposal evidence", "Requirement", "Source")}
                      for row in issues], hide_index=True, width="stretch")
    by_name = {row["Check"]: row for row in result["checks"]}
    with st.expander("Underwriting guidelines and risk controls"):
        for i, rule in enumerate(research["rules"], 1):
            st.markdown(f"**G{i} · {rule['title']}**")
            st.text(rule["text"])
    with st.expander("Comparable account reviews", expanded=True):
        st.caption("These examples share the peril and hazard tier. Their review status does not determine this proposal.")
        if not research["cases"]:
            st.info("No comparable reviews verified for this submission.")
        for row in research["cases"]:
            st.markdown(f"**{row['title'].removesuffix(' · Fictional')} · §{row['number']}**")
            st.text(row["text"].removeprefix("## "))
    st.markdown("#### AI insights and broker questions")
    if questions:
        for item in questions:
            with st.container(border=True):
                st.markdown(f"**{item.check}**")
                st.text(item.significance)
                check = by_name[item.check]
                st.caption(f"{check['Source']} · {check['Proposal evidence']}".replace("$", r"\$"))
                st.caption("Ask the broker")
                st.text(item.question)
    else:
        st.info("Local AI questions are unavailable. The assessment above uses the underwriting rules.")
    with st.expander("All checks and supporting evidence"):
        st.dataframe(result["checks"], hide_index=True, width="stretch")
        st.caption("Based on the training underwriting manual and deductible schedule. "
                   "Missing, duplicated or unsupported fields require manual review.")
        for page, body in enumerate(result["pages"].values(), 1):
            st.markdown(f"**Page {page}**")
            st.text(body)
    st.markdown("#### Underwriter decision")
    st.caption("Record a training decision for this session only. This does not bind coverage.")
    with st.form("proposal_signoff", clear_on_submit=True):
        choices = ["Defer", "Refer to specialist"]
        if result["decision"] == "Recommend approval":
            choices.append("Approve")
        choice = st.selectbox("Decision", choices, index=None)
        reviewer = st.text_input("Underwriter")
        rationale = st.text_area("Decision rationale")
        if st.form_submit_button("Record session decision"):
            if choice and reviewer.strip() and rationale.strip():
                st.session_state.proposal_disposition = (choice, reviewer.strip(), rationale.strip())
            else:
                st.warning("Select a decision and enter your name and rationale.")
    if st.session_state.get("proposal_disposition"):
        st.text(" · ".join(st.session_state.proposal_disposition))
