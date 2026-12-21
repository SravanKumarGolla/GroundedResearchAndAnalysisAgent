"""Support commercial property renewal decisions with case evidence."""
import json
from html import escape
from uuid import uuid4

import streamlit as st

from agent import _get_model_configuration, ConfigurationError
from branding import APP_NAME
from insurance.cloud import CloudSearch, MODES, STATE
from insurance.proposal_view import proposal_panel
from insurance.guidance import prompts_for
from insurance.synthetic import CASES, archive, documents
from insurance.pipeline import VectorStore
from insurance.research import research
from insurance.dashboard import account_panel, portfolio, decision_form, history_panel
from insurance.decisions import assess
from ui_theme import apply_focus_style

st.set_page_config(page_title=APP_NAME, layout="wide")
apply_focus_style()
st.caption("COMMERCIAL PROPERTY / DECEMBER 2026")
st.title("Underwriting Decision Support")
account_tab, proposal_tab = st.tabs(["Account Review", "New Proposal"])
with account_tab:
    st.html(
        '<div class="renewal-purpose">Review <strong>loss history</strong>, verify '
        '<strong>proposed deductibles</strong> and identify <strong>outstanding requirements</strong> '
        'before deciding whether to approve a renewal or refer it for specialist review.</div>'
    )
    options = {c["code"]: c for c in CASES}
    selection = st.selectbox("Account / Company", [*options, "All accounts"], key="renewal_account",
                             format_func=lambda k: f"{k} · {options[k]['name']}" if k in options else k)
    account = selection if selection in options else None
    case = options.get(account)
    if case:
        st.html(
            '<div class="renewal-highlights">'
            f'<span class="peril">Primary peril · <strong>{escape(case["peril"])}</strong></span>'
            f'<span>Review status · <strong>{escape(case["status"])}</strong></span>'
            '</div>'
        )
    docs = documents(account)
    with st.expander("Account Documents"):
        selected = st.selectbox("Document", list(docs), format_func=lambda title: title.removesuffix(" · Fictional"))
        body = docs[selected].replace("Fictional training file", "Training file", 1)
        st.markdown(body.replace("$", r"\$"))
        st.download_button("Download full library", archive(), "renewals.zip", "application/zip")
    st.divider()
    cloud = (STATE.exists() and json.loads(STATE.read_text())["namespace"].startswith("synthetic-v2-")
             and st.checkbox("Search the shared underwriting library", value=True,
                             help="Searches are sent to the cloud library. Uncheck to search local copies only."))
    if cloud:
        labels = {"Hybrid": "Meaning and keywords", "Dense": "Meaning only", "BM25": "Keywords only"}
        mode = st.radio("Retrieval Methodology", MODES, format_func=labels.get, horizontal=True)
    else:
        st.caption("Searching local copies of the underwriting documents.")
    left, right = st.columns(2)
    rerank = left.checkbox("Prioritize the most relevant evidence", value=True)
    generate = right.checkbox("Draft an answer with references", value=False)
    if generate:
        try:
            _get_model_configuration()
        except ConfigurationError:
            generate = False
            st.info("Configure a chat model to enable answers. Search is available.")

    question_key = f"library-{account}"
    guidance_key = "show_underwriting_guidance"


    def choose_prompt(prompt):
        st.session_state[question_key] = prompt
        st.session_state[guidance_key] = False


    if st.button("Underwriting Guidance", key="guidance_button", icon=":material/lightbulb:"):
        st.session_state[guidance_key] = not st.session_state.get(guidance_key, False)
    if st.session_state.get(guidance_key):
        with st.container(border=True):
            st.markdown(f"**{case['name']} · {case['peril']}**" if case else "**All accounts · Portfolio review**")
            st.caption("Select a question to edit it before searching.")
            for i, prompt in enumerate(prompts_for(case)):
                st.button(prompt, key=f"prompt-{account}-{i}", on_click=choose_prompt, args=(prompt,))

    if question_key not in st.session_state:
        st.session_state[question_key] = case["question"] if case else prompts_for(None)[0]
    question = st.text_area("Underwriting question", key=question_key, max_chars=600)
    context = (account, question, mode if cloud else "Local", rerank, generate)
    if st.session_state.get("review_context") != context:
        st.session_state.pop("review_snapshot", None)
    if st.button("Review Proposal for Approval" if account else "Review Portfolio",
                 type="primary", disabled=not question.strip()):
        st.session_state.pop("review_snapshot", None)
        answer, trace = None, []
        with st.spinner("Reviewing underwriting evidence…"):
            try:
                store = CloudSearch(mode, account) if cloud else VectorStore(documents(account, search=True), "Semantic")
                if generate:
                    try:
                        answer, passages, trace = research(store, question, rerank)
                    except Exception:
                        st.warning("Answer generation failed. Showing search results only.")
                        passages = store.search(question, rerank)
                else:
                    passages = store.search(question, rerank)
            except Exception as exc:
                st.error(f"Search failed ({type(exc).__name__}).")
                st.stop()
        evidence = [{"source": p.cite.replace(" · Fictional ·", " ·"), "text": p.text} for p in passages]
        try:
            row = assess(case) if case else None
        except (KeyError, ValueError, OSError, StopIteration):
            row = None
        st.session_state.review_context = context
        st.session_state.review_snapshot = dict(id=uuid4().hex, row=row, question=question,
                                                answer=answer, trace=trace, evidence=evidence)

    snapshot = st.session_state.get("review_snapshot")
    if snapshot:
        st.divider()
        answer, trace, evidence = snapshot["answer"], snapshot["trace"], snapshot["evidence"]
        if answer:
            st.subheader("Draft answer")
            st.text(answer)
            st.caption("Citation numbers are checked automatically. Verify that each passage supports the claim.")
        elif generate:
            st.info("No supported answer with valid citation numbers was returned.")
        if len(trace) > 1:
            with st.expander("Research queries"):
                st.text("\n".join(trace))
        if not account:
            portfolio(question)
        elif snapshot["row"]:
            account_panel(snapshot)
        else:
            st.warning("Insufficient evidence or inconsistent figures. Check the account files before recording a decision.")
        if not evidence:
            st.info("No matches. Try different wording or search by meaning and keywords.")
        else:
            with st.expander("Supporting evidence", expanded=not answer and not account):
                for i, passage in enumerate(evidence, 1):
                    st.text(f"[{i}] {passage['source']}")
                    st.text(passage["text"])
        if snapshot["row"]:
            decision_form(snapshot)
    with st.expander("Decision history"):
        history_panel(account)

with proposal_tab:
    proposal_panel()
