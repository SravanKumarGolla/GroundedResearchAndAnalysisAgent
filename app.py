"""Streamlit entry point and optional CSV analysis tool."""

from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re

import pandas as pd
import plotly.express as px
import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent import (
    MAX_TOOL_CALLS,
    ConfigurationError,
    build_agent,
)
from schemas import CSVAnalysisResponse
from branding import APP_NAME
from tools import ToolCallLimitExceeded
from ui_theme import apply_focus_style, navigation_menu

LOGGER = logging.getLogger(__name__)
PREVIEW_ROWS = 10
ANALYSIS_TOOL_NAMES = {
    "profile_dataset",
    "preview_rows",
    "filter_numeric_rows",
    "aggregate_data",
    "prepare_chart",
}


def _read_csv(file_bytes: bytes) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(file_bytes))


def _content_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            str(block.get("text", ""))
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )
    return str(content)


def _safe_error_detail(error: Exception) -> str:
    detail = str(error).replace("\r", " ").replace("\n", " ").strip()
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if api_key and api_key.lower() != "ollama":
        detail = detail.replace(api_key, "[REDACTED]")
    detail = re.sub(
        r"(?i)\b(?:sk-[A-Za-z0-9_-]{8,}|Bearer\s+\S+)\b",
        "[REDACTED]",
        detail,
    )
    detail = re.sub(
        r"(?i)(api[_ -]?key|authorization)\s*[:=]\s*\S+",
        r"\1=[REDACTED]",
        detail,
    )
    detail = re.sub(
        r"https?://[^/\s:@]+:[^/\s@]+@",
        "[REDACTED_URL]@",
        detail,
    )
    return detail[:500] or "No additional error detail was provided."


def _structured_response_or_grounded_fallback(
    response: CSVAnalysisResponse | None,
    fallback_answer: str | None,
    tool_results: list[ToolMessage],
) -> CSVAnalysisResponse | None:
    if response is not None:
        return response
    if not fallback_answer:
        return None

    for tool_message in tool_results:
        try:
            result = json.loads(_content_text(tool_message.content))
        except (TypeError, ValueError):
            continue
        if isinstance(result, dict) and "error" not in result:
            return CSVAnalysisResponse(status="answered", answer=fallback_answer)
    return None


def _render_tool_result(tool_message: ToolMessage) -> None:
    st.caption(f"Tool: {tool_message.name}")
    try:
        result = json.loads(_content_text(tool_message.content))
    except (TypeError, ValueError):
        st.write(_content_text(tool_message.content))
        return

    if "error" in result:
        st.warning(result["error"])
        return

    if tool_message.name == "prepare_chart":
        data = pd.DataFrame(result.get("data", []))
        if data.empty:
            st.info("The chart tool returned no plottable data.")
        elif result.get("chart_type") == "scatter":
            st.scatter_chart(
                data,
                x=result["x"],
                y=result["y"],
                x_label=result["x"],
                y_label=result["y"],
            )
        else:
            x_column = result.get("x", "label")
            y_column = result.get("y", "count")
            if result.get("chart_type") == "line":
                st.line_chart(data, x=x_column, y=y_column)
            else:
                st.bar_chart(data, x=x_column, y=y_column)
        if result.get("truncated"):
            st.caption("Chart data was limited to the first 100 rows.")
        return

    if tool_message.name in {"preview_rows", "filter_numeric_rows"}:
        rows = result.get("rows", [])
        if rows:
            st.dataframe(pd.DataFrame(rows), width="stretch")
        matching_rows = result.get(
            "row_count", result.get("matched_count", len(rows))
        )
        st.caption(f"Showing {len(rows)} of {matching_rows} matching row(s).")
        if result.get("truncated"):
            st.caption("The result was capped to keep the preview small.")
        return

    if tool_message.name == "profile_dataset":
        st.json(result)
        return

    if tool_message.name == "aggregate_data":
        if result.get("groups"):
            st.dataframe(pd.DataFrame(result["groups"]), width="stretch")
        else:
            st.json(result)


def _render_basic_charts(dataframe: pd.DataFrame) -> None:
    numeric_columns = list(dataframe.select_dtypes(include="number").columns)
    categorical_columns = [
        column
        for column in dataframe.select_dtypes(exclude="number").columns
        if dataframe[column].nunique(dropna=True) <= 20
    ]

    chart_columns = st.columns(3)
    if numeric_columns:
        with chart_columns[0]:
            selected = numeric_columns[0]
            st.caption(f"Distribution of {selected}")
            st.plotly_chart(
                px.histogram(dataframe, x=selected, title=f"{selected} distribution"),
                width="stretch",
            )
        with chart_columns[1]:
            means = dataframe[numeric_columns].mean().dropna().head(8)
            st.caption("Average by numeric column")
            st.bar_chart(means)
    if categorical_columns:
        with chart_columns[2]:
            selected = categorical_columns[0]
            counts = dataframe[selected].value_counts(dropna=False).head(10)
            st.caption(f"Most common {selected} values")
            st.bar_chart(counts)


def csv_analysis() -> None:
    st.set_page_config(page_title=f"{APP_NAME} · CSV Analysis", page_icon="📊", layout="wide")
    apply_focus_style()
    st.title("CSV Analysis Agent")
    st.page_link("pages/2_Underwriting_Decision_Support.py", label="Underwriting Decision Support")
    st.page_link("pages/1_Property_Review.py", label="Open the flood and wildfire underwriting workbench")
    st.write("Upload a CSV and ask questions answered using validated analysis tools.")

    uploaded_file = st.file_uploader("Upload a CSV file", type=["csv"])
    if uploaded_file is None:
        st.info("Upload a CSV file to begin.")
        return

    file_bytes = uploaded_file.getvalue()
    file_hash = hashlib.sha256(file_bytes).hexdigest()
    try:
        dataframe = _read_csv(file_bytes)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError, ValueError):
        st.error("This file could not be read as a valid CSV. Check its encoding and format.")
        return

    if dataframe.empty or len(dataframe.columns) == 0:
        st.error("The CSV is empty or contains no data rows.")
        return

    if st.session_state.get("dataset_hash") != file_hash:
        st.session_state["dataset_hash"] = file_hash
        st.session_state["chat_history"] = []

    st.subheader(uploaded_file.name)
    metric_columns = st.columns(4)
    metric_columns[0].metric("Rows", f"{len(dataframe):,}")
    metric_columns[1].metric("Columns", f"{len(dataframe.columns):,}")
    metric_columns[2].metric("Missing values", f"{int(dataframe.isna().sum().sum()):,}")
    metric_columns[3].metric(
        "Numeric columns",
        f"{len(dataframe.select_dtypes(include='number').columns):,}",
    )
    st.write("**Columns:**", ", ".join(str(column) for column in dataframe.columns))

    with st.expander("Data preview", expanded=True):
        st.dataframe(dataframe.head(PREVIEW_ROWS), width="stretch")
    _render_basic_charts(dataframe)

    st.subheader("Ask about your data")
    for entry in st.session_state.get("chat_history", []):
        with st.chat_message(entry["role"]):
            st.markdown(entry["content"])
            if entry.get("status") == "insufficient_data":
                st.caption("The dataset did not contain enough information.")
            elif entry.get("status") == "unsupported":
                st.caption("This request is outside the CSV analysis agent's scope.")
            for tool_result in entry.get("tool_results", []):
                _render_tool_result(tool_result)

    prompt = st.chat_input("Ask a question about this CSV")
    if not prompt:
        return

    st.session_state["chat_history"].append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            agent = build_agent(dataframe)
            history = [
                HumanMessage(content=entry["content"])
                if entry["role"] == "user"
                else AIMessage(content=entry["content"])
                for entry in st.session_state["chat_history"][:-1]
            ]
            history.append(HumanMessage(content=prompt))
            tool_results: list[ToolMessage] = []
            structured_response: CSVAnalysisResponse | None = None
            fallback_answer: str | None = None

            with st.status("Analyzing your CSV...", expanded=True) as status:
                for update in agent.stream(
                    {"messages": history},
                    config={"recursion_limit": 2 * MAX_TOOL_CALLS + 2},
                    stream_mode="updates",
                ):
                    for node_update in update.values():
                        response = node_update.get("structured_response")
                        if isinstance(response, CSVAnalysisResponse):
                            structured_response = response
                        for message in node_update.get("messages", []):
                            if isinstance(message, ToolMessage):
                                if message.name in ANALYSIS_TOOL_NAMES:
                                    tool_results.append(message)
                                    status.write(f"Used `{message.name}`")
                            elif isinstance(message, AIMessage) and not message.tool_calls:
                                text = _content_text(message.content).strip()
                                if text:
                                    fallback_answer = text
                status.update(label="Analysis complete", state="complete")

            structured_response = _structured_response_or_grounded_fallback(
                structured_response,
                fallback_answer,
                tool_results,
            )
            if structured_response is None:
                raise RuntimeError("Agent did not return its required structured response.")
            answer = structured_response.answer
            st.markdown(answer)
            if structured_response.status == "insufficient_data":
                st.caption("The dataset did not contain enough information.")
            elif structured_response.status == "unsupported":
                st.caption("This request is outside the CSV analysis agent's scope.")
            for result in tool_results:
                _render_tool_result(result)
            st.session_state["chat_history"].append(
                {
                    "role": "assistant",
                    "content": answer,
                    "status": structured_response.status,
                    "tool_results": tool_results,
                }
            )
        except Exception as error:
            LOGGER.error(
                "Agent request failed (%s): %s",
                type(error).__name__,
                _safe_error_detail(error),
            )
            if isinstance(error, ConfigurationError):
                failure_message = (
                    "Model configuration is invalid. Check `MODEL_PROVIDER`, "
                    "`OPENAI_MODEL`, and the provider credentials in your `.env` file."
                )
            elif isinstance(error, ToolCallLimitExceeded):
                failure_message = (
                    f"This turn reached the {MAX_TOOL_CALLS}-tool analysis limit. "
                    "Ask a narrower question and try again."
                )
            else:
                failure_message = (
                    "I couldn't complete that analysis. Check your API configuration "
                    "and connection, then try again."
                )
            st.error(failure_message)
            if not isinstance(error, (ConfigurationError, ToolCallLimitExceeded)):
                st.caption("See the Streamlit terminal for a redacted diagnostic.")
            st.session_state["chat_history"].append(
                {"role": "assistant", "content": failure_message}
            )


def portfolio_page():
    from insurance.dashboard import portfolio, history_panel
    st.set_page_config(page_title=f"{APP_NAME} · Portfolio Intelligence", layout="wide")
    apply_focus_style()
    st.caption("COMMERCIAL PROPERTY / DECEMBER 2026")
    st.title("Portfolio Intelligence")
    view = st.radio("Portfolio view", ["Property exposure", "Claims and reserves"], horizontal=True)
    portfolio(view)
    with st.expander("Decision history"):
        history_panel()


def evaluation_page():
    from insurance.evaluation_view import show_evaluation
    st.set_page_config(page_title=f"{APP_NAME} · AI Performance & Evaluation", layout="wide")
    apply_focus_style()
    st.caption("COMMERCIAL PROPERTY / QUALITY REVIEW")
    st.title("AI Performance & Evaluation")
    show_evaluation()


def main() -> None:
    workbench = "pages/2_Underwriting_Decision_Support.py"
    links = [
        st.Page(workbench, title="Underwriting Decision Support", icon=":material/assignment_turned_in:", default=True, url_path="home"),
        st.Page(portfolio_page, title="Portfolio Intelligence", icon=":material/donut_large:", url_path="Portfolio_Intelligence"),
        st.Page(evaluation_page, title="AI Performance & Evaluation", icon=":material/monitoring:", url_path="AI_Performance"),
    ]
    page = st.navigation([*links,
        st.Page(workbench, title="Underwriting Decision Support", url_path="Underwriting_Decision_Support"),
        st.Page("pages/1_Property_Review.py", title="Property Review", url_path="Property_Review"),
        st.Page(csv_analysis, title="CSV Analysis", url_path="CSV_Analysis"),
    ], position="hidden")
    navigation_menu(links, page)
    page.run()


if __name__ == "__main__":
    main()
