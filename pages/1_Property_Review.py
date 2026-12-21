"""Commercial insurance research workspace."""
import streamlit as st

from agent import ConfigurationError, _get_model_configuration
from branding import APP_NAME
from insurance.evaluation_view import retrieval_study
from insurance.pipeline import RULES, VectorStore, demo, load_document, scenario, schedule_clause
from insurance.research import research
from ui_theme import apply_focus_style

st.set_page_config(page_title=f"{APP_NAME} · Property Review", layout="wide")
apply_focus_style()
st.caption("COMMERCIAL PROPERTY   /   FLOOD + WILDFIRE")
st.title("Underwriting workbench")
st.write("Trace policy language, check missing evidence and compare deductible scenarios.")
review, desk, lab = st.tabs(["Document research", "Scenario calculator", "Retrieval study"])

with review:
    source = st.radio("Evidence set", ["Harbor Works", "My documents"], horizontal=True)
    docs = demo()
    if source == "My documents":
        docs = {}
        files = st.file_uploader("Text PDFs or UTF-8 documents · 10 MB total",
                                 type=["pdf", "txt", "md"], accept_multiple_files=True)
        try:
            if sum(f.size for f in files) > 10_000_000:
                raise ValueError("Reduce the total upload to 10 MB.")
            for n, f in enumerate(files, 1):
                docs.update(load_document(f"{n}. {f.name}", f.getvalue()))
            if sum(map(len, docs.values())) > 1_000_000:
                raise ValueError("Use a smaller packet (one million characters maximum).")
        except Exception as exc:
            docs = {}
            st.error(str(exc) if type(exc) is ValueError else "Unable to extract text. Check encryption and OCR.")
    if docs:
        with st.expander(f"Source viewer · {len(docs)} documents or pages"):
            selected = st.selectbox("Source", list(docs))
            st.text(docs[selected])
        left, right = st.columns([2, 1])
        strategy = left.radio("Chunking", ["Semantic", "Fixed"], horizontal=True)
        rerank = right.toggle("Rerank top 10", value=True)
        agent = st.checkbox("Use research agent for a cited synthesis")
        if agent:
            try:
                provider, _, name, _ = _get_model_configuration()
                st.info(f"Questions and retrieved excerpts will go to {provider} ({name}). "
                        "Use only authorized documents. Verify each claim against its citation.")
            except ConfigurationError as exc:
                st.warning(str(exc))
                agent = False
        question = st.text_input("Research question", key=source, max_chars=600,
                                 value="Compare flood and wildfire waiting periods" if source != "My documents" else "")
        if st.button("Review evidence", type="primary", disabled=not question.strip()):
            index = VectorStore(docs, strategy)
            answer, hits, trace = None, index.search(question, rerank), [question]
            if agent:
                with st.spinner("Checking the packet…"):
                    try:
                        answer, hits, trace = research(index, question, rerank)
                    except Exception:
                        st.warning("Model unavailable or tool call failed. Showing local search.")
                if answer:
                    st.subheader("Draft answer")
                    st.text(answer)
                else:
                    st.caption("No validated citation list returned. Review the passages directly.")
            if len(trace) > 1:
                with st.expander("Agent searches"):
                    st.text("\n".join(trace))
            st.subheader("Retrieved passages")
            st.caption("Local keyword matches may be partial. Section numbers depend on the splitter.")
            if not hits:
                st.warning("No matching evidence. Try terms from the documents.")
            for i, chunk in enumerate(hits, 1):
                with st.container(border=True):
                    st.text(f"[{i}] {chunk.cite}")
                    st.text(chunk.text)

with desk:
    st.warning("Sample schedule v1 only. This exercise ignores uploads and cannot issue a quote.")
    st.subheader("Harbor Works · one warehouse")
    st.caption("Defaults come from the sample submission and loss runs. Change them to explore alternatives.")
    a, b = st.columns(2)
    building = a.number_input("Building ($)", 1, 10**11, 3200000, step=10000)
    contents = b.number_input("Contents ($)", 0, 10**11, 800000, step=10000)
    prior = st.checkbox("Prior catastrophe loss", True)
    for col, peril in zip(st.columns(2), RULES):
        with col, st.container(border=True):
            st.subheader(peril)
            tier = st.selectbox(f"{peril} hazard tier", [*RULES[peril], "Unknown"], int(peril == "Flood"))
            complete = st.checkbox(f"{peril} evidence and controls verified")
            values, reasons = scenario(peril, tier, building, contents, complete, prior)
            if values:
                st.metric("Illustrative deductible", "$" + format(values["Deductible"], ","))
                st.text(schedule_clause(peril, tier).splitlines()[1])
                st.text("Location TIV = $" + format(values["TIV"], ","))
                st.caption("Annual aggregate before erosion" if peril == "Flood" else "Per occurrence")
            if reasons:
                st.warning("Refer for review · " + " · ".join(reasons))
            else:
                st.info("Ready for human review")
    with st.expander("Check the underlying documents"):
        for name, body in demo().items():
            st.text(name)
            st.text(body)

with lab:
    retrieval_study()
