# CSV Analysis Agent

A Streamlit chat app that analyzes an uploaded CSV using bounded, read-only tools
orchestrated with LangChain's LangGraph-based `create_agent`.

The agent is prompted as the **CSV Analysis Agent** and returns a validated
structured response with a `status` (`answered`, `insufficient_data`, or
`unsupported`) and a user-facing `answer`. The chat UI displays the answer and
uses the status to clarify unsupported or unanswerable requests. Some local models
may return plain text after using an analysis tool instead of calling the structured
response tool; the UI wraps that text in the response schema only when a successful
analysis-tool result was returned.

Example structured result:

```json
{
  "status": "answered",
  "answer": "There are 2 rows with ratings between 2 and 3."
}
```

## Requirements

- Python 3.12 or newer (Python 3.12 or 3.13 is recommended for broad package wheel support)
- Either a local Ollama installation, or an API key for the model provider you configure

## Code layout

- `agent.py` configures the model and LangGraph agent.
- `prompts.py` builds the system prompt and adds bounded column-name context.
- `schemas.py` defines the validated Pydantic response model.
- `tools.py` contains the safe, read-only dataset tools; `app.py` contains the Streamlit UI.

## One-time setup

1. Create and activate a virtual environment:

   ```powershell
   py -3.13-64 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Create `.env` from the example if you do not already have one:

   ```powershell
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   ```

4. Choose a model provider by editing `.env`.

   **Local Ollama** (runs on your computer, no model API charges):

   ```dotenv
   MODEL_PROVIDER=ollama
   OPENAI_API_KEY=ollama
   OPENAI_MODEL=qwen3:8b
   OPENAI_BASE_URL=http://localhost:11434/v1
   ```

   **OpenAI API** (uses your OpenAI API key and account billing):

   ```dotenv
   MODEL_PROVIDER=openai
   OPENAI_API_KEY=your-openai-api-key
   OPENAI_MODEL=your-enabled-model-name
   ```

   Replace the placeholders with your own credentials and an enabled model name.
   In OpenAI mode the app uses the official OpenAI API endpoint; `OPENAI_BASE_URL`
   is ignored, so you can leave or remove the Ollama URL when switching providers.
   Never commit `.env` or share your API key. Restart Streamlit after changing
   provider settings.

## How to run this Agent

### With local Ollama

1. Install Ollama from [ollama.com/download](https://ollama.com/download) if it is
   not already installed.
2. Open a PowerShell terminal in the project folder and start Qwen3:

   ```powershell
   & "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" run qwen3:8b
   ```

   The initial run downloads the model (about 5.2 GB). Leave this terminal open
   and Ollama running. The app disables Qwen's optional reasoning mode to reduce
   delay; dataset calculations still run in the validated analysis tools.
3. Open a second PowerShell terminal in the project folder, activate the virtual
   environment, and start Streamlit:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   python -m streamlit run app.py
   ```

### With the OpenAI API

1. Set `MODEL_PROVIDER=openai`, your API key, and an enabled model in `.env` as
   shown above.
2. Open PowerShell in the project folder and run:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   python -m streamlit run app.py
   ```

   Ollama does not need to be running in OpenAI mode.

Open the local URL printed by Streamlit, usually `http://localhost:8501`, and
upload a CSV. Use `python -m streamlit` so Streamlit runs from the active virtual
environment. If dependencies are not installed yet, run
`python -m pip install -r requirements.txt` first.

On Windows, if installation on Python 3.15 ARM64 tries to build `pyarrow` or
`tiktoken` from source, use an installed x64 Python 3.13 interpreter as shown above.
If Python reports that Windows Application Control blocked a LangGraph native module
such as `ormsgpack` or `meteorjson`, run the app in a Python environment approved by
your device policy or ask your administrator to approve those dependencies.

The app sends user questions, conversation context, and bounded tool results to the
configured model. In Ollama mode these stay on your machine; in OpenAI mode they
are sent to OpenAI. It does not send the full CSV as model context; the CSV is held
in the running app process and only the explicit analysis tools can read it.

## Example questions

- How many rows and columns are in this dataset?
- Which columns have missing values?
- What is the average `amount` grouped by `region`?
- Show rows where `rating` is greater than 4.
- Show rows where `rating` is between 2 and 3.
- Show up to 10 rows where `status` is `complete`.
- Make a bar chart of `category` against `amount`.
- What is the distribution of `age`?

Replace the example column names with names from the uploaded file. Aggregations
other than count require numeric columns; numeric row filters support `>`, `>=`,
`<`, `<=`, `==`, `!=`, and inclusive `between` ranges. Charts validate their
requested columns and types. Each turn is limited to six tool calls, previews and
filter results to 20 rows, chart data to 100 rows, and grouped results to 100
groups.

## Tests

```powershell
python -m unittest discover -s tests
```
