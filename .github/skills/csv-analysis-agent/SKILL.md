---
name: csv-analysis-agent
description: Maintain and extend the CSV Analysis Agent using its safe analysis tools, Streamlit UI, and LangGraph orchestration.
---

# CSV Analysis Agent skill

Use this skill when developing or debugging this project.

## Architecture

- `app.py` owns CSV upload, display, chat history, and rendering of chart and tool results.
- `agent.py` configures `ChatOpenAI` with the Responses API and constructs the LangChain `create_agent`.
- `prompts.py` contains the system prompt and bounded dataset-column context.
- `schemas.py` contains the Pydantic structured response model.
- `tools.py` owns all dataset analysis. Tools are read-only and receive only the uploaded in-memory dataframe.
- Tests for tool behavior live under `tests/`.

## Safety and grounding requirements

- Never add arbitrary code execution, `eval`, generated SQL, or agent filesystem tools.
- Keep dataset facts behind explicit tools. Do not pass the full dataframe to the model.
- Validate all tool columns, aggregations, filters, and chart types against the active dataframe.
- Preserve the per-turn analysis call budget and all existing row, group, chart, and profile limits.
- Keep tool results compact and safe to serialize. Do not expose API credentials or raw exception traces in the UI.
- When a requested answer cannot be derived from the CSV, say so instead of guessing.
- Preserve the structured response contract: status is `answered`, `insufficient_data`, or `unsupported`, and `answer` contains the user-facing response.
- If a local model returns plain text after analysis, normalize it to the response schema only when an analysis tool returned a successful result; never use this fallback without tool grounding.

## Validation

Run focused tests with `python -m unittest discover -s tests`. For UI or agent changes,
also check Python syntax and confirm dependency/API compatibility with the versions
in `requirements.txt`.
