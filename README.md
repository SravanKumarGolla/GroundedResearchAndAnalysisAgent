# Commercial property research and CSV analysis

[Project documentation — Underwriting Decision Support, Portfolio Intelligence and AI Performance & Evaluation](PROJECT_DOCUMENTATION.md)

## New business

Open **Underwriting Decision Support → New Proposal**. Select Flood or Wildfire, choose
**Try sample proposal** or upload a matching PDF or UTF-8 text file, then click
**Generate AI Insights**. Use training data only.

The [flood](insurance/samples/Flood-proposal.pdf) and [wildfire](insurance/samples/Wildfire-proposal.pdf)
examples double as field templates. Regenerate them with `python -m insurance.sample_proposals`.
Use one labelled field per line, one location, whole USD and Yes/No declarations.
Only explicit fields qualify for automatic checks. For missing labels, local Ollama looks for
verbatim quotes in the first 12,000 characters. Suggestions require a corrected submission.
Missing or duplicate required fields defer the proposal. Scans need OCR first.

The training schedule uses the greater of the fixed minimum and a percentage of building plus
contents, rounded up to whole dollars. The manual supplies the waiting periods, controls and
loss checks. The screen treats the scheduled sublimit as a cap.

### Proposal research

With Pinecone configured, run `python -m insurance.cloud index` for the renewal library
and `python -m insurance.cloud guides` for the manual and schedule. Each uses a distinct
versioned namespace in the dense and BM25 indexes. Refresh the guides after changing the rules.
Both indexing and searches consume Pinecone quota.

Hybrid retrieval reranks the applicable clauses and up to two same-peril, same-tier reviews.
Ollama selects a related account and document type for one additional search. Only catalog
options are allowed. The model drafts follow-ups using the retrieved evidence and calculated
requirements. Examples cannot set terms. Citations identify the rule for each check and do
not independently validate generated prose. Review original evidence before signing off.

The research log distinguishes local fallback from Pinecone and default from AI-selected
follow-ups. Missing model access leaves rule checks available. Uploaded files, customer names
and raw proposal text stay out of Pinecone. Underwriters can record a session-only decision.
Approval is unavailable while checks remain open. No proposal is saved to renewal history.

## Run locally

Run these PowerShell commands from this directory with the project virtual environment.

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe branding.py
.venv\Scripts\python.exe -m streamlit run app.py
```

The home page opens **Underwriting Decision Support** for [ten fictional commercial renewals](insurance/LIBRARY.md). The shared underwriting library is selected by default when indexed. Uncheck it to search local copies. The left menu also opens **Portfolio Intelligence** and **AI Performance & Evaluation**. Use the bottom-left arrows to switch between labels and icons or icons alone. The original calculator and uploads at `/Property_Review` and CSV tool at `/CSV_Analysis` remain accessible by direct URL.

## Decision dashboard

Choose an account and submit a question. Enable **Draft an answer with references** for optional model synthesis. The dashboard uses question keywords to select Decision, Terms, Claims or Readiness. Switch views manually to explore the same snapshot without repeating the search. Select **All accounts** for portfolio charts, open reserves and a CSV export.

Search produces the Q&A evidence. A separate Python check reads the five local documents per account for financial totals and documented actions. The dashboard covers the primary peril and one selected prior event per account. Its two demo recommendations are Refer for any outstanding reserve, excess requested limit or review status other than Ready for sign-off, and Approve otherwise. The rules are illustrative and do not predict loss or authorize binding. Missing or inconsistent required figures prevent saving a new decision. Simulated changes stay separate from recorded terms.

Select one of four outcomes, enter your reviewer name and rationale, and save. Each save adds a snapshot to `insurance/.reviews/decisions.sqlite3` on the Streamlit host. Use **Decision history** to download earlier PDFs. Before saving, report downloads are drafts. The database is shared across sessions on that host. Reviewer names are self-reported and the log has no authentication or tamper protection. Use training information only.

See **Property Review → Retrieval study** for the [saved Pinecone benchmark](insurance/renewal-results.csv). Each of ten account-specific questions has a target document and evidence phrase. The comparison measures retrieval only. Running it again uses Pinecone quota.

## Answer quality and speed

Open **AI Performance & Evaluation → Answer quality & speed**. Select an account, edit the question if needed and choose **Compare answers**. This runs the same agent with Dense, BM25, Hybrid and Hybrid plus reranking, including optional follow-up searches. The last completed comparison is held in the Streamlit session. Download JSON to retain the answers, evidence, scores, search queries and timings. Comparisons do not write underwriting decisions.

- RAGAS 0.4.4 Faithfulness tests atomic claims against all retrieved evidence. AnswerRelevancy uses one reverse-generated question per answer and Pinecone query embeddings to keep evaluation cost bounded.
- Citation checks validate each line's passage numbers and ask the configured model whether the cited passages together support that line. Review any unsupported or contradictory claim. The answer model also serves as judge, so these are review signals with possible errors. They cannot establish real-world accuracy.
- Response time includes retrieval (including reranking), generation (including follow-up calls), and agent overhead. Evaluation runs separately. The four methods run sequentially, so model warm-up and network variability can affect timings. Missing results are unscored.
- Running this uses the configured chat provider and Pinecone quota. Use only training questions. The separate **Retrieval benchmarks** tab retains both existing studies.

## Optional Pinecone search for fictional documents

Each of the ten accounts has a submission, claims extract, inspection, unsigned draft schedule and underwriting review. Only the 50 files listed by the library loader are eligible for indexing. All terms are invented. The app does not download web documents.

To intentionally send these fictional texts to Pinecone, configure PINECONE_API_KEY in .env and run the following. This consumes Pinecone quota.

```powershell
.venv\Scripts\python.exe -m insurance.cloud index
.venv\Scripts\python.exe -m insurance.cloud search --mode Hybrid --rerank
```

The index command creates or reuses property-rag-dense and property-rag-bm25, writes to a synthetic-v2 namespace and stores BM25 statistics in insurance/.synthetic/active.json. Refresh Underwriting Decision Support to enable optional cloud retrieval.

| Search | Implementation |
|---|---|
| Dense | Pinecone llama-text-embed-v2 passage/query embeddings, 1024 dimensions, cosine nearest neighbors in property-rag-dense |
| BM25 | Local corpus IDF and length-normalized term frequency (k1 1.5, b 0.75), sparse dot product in property-rag-bm25 |
| Hybrid | Top 12 from each index, reciprocal rank fusion with constant 60, optional Pinecone bge-reranker-v2-m3, five passages per search |

The agent can search again, then generates a cited answer with the configured model. Citation checks validate passage numbers only. Review the fictional source for context and extraction errors. Each follow-up search may incur inference and query usage. The Property Review benchmark evaluates the local demo only.

Try asking about the illustrative flood deductible or the missing barrier test.

## Local property review

1. Start with Harbor Works and compare flood and wildfire waiting periods. Open the source viewer to check the original language.
2. Enable **Use research agent** for generated answers. Follow the provider setup below. The model needs tool calling. Try “Compare the submitted evidence with the manual for each peril. What is missing?” The agent starts with local retrieval and can request four additional searches. It checks citation numbers on each answer line. Review the actual text for factual support.
3. In **Scenario calculator**, change a hazard tier or lower the building value to see the minimum take effect. Each fictional deductible is the greater of the floor and the rate times building plus contents, rounded up to a whole dollar. Tiers are supplied inputs. Unknown tiers block calculation. A prior catastrophe loss or missing verification triggers referral. Amounts are illustrative even when referred.
4. In **Retrieval study**, inspect individual ranks or download the experiment. See the [comparison report](insurance/REPORT.md). Rebuild with `python -m insurance.evaluate` and test with `python -m unittest discover -s tests`.

### Document handling

**My documents** replaces the sample research packet with text PDFs, Markdown or UTF-8 text. Use trusted, authorized files only. PDF pages are indexed separately. Scans require OCR first. Tables may lose layout. Search runs in memory on the Streamlit host. Agent mode sends the question and retrieved text to the configured provider. Leave it off for local search only. The calculator and benchmark always use fictional rules and data.

[Pipeline](insurance/pipeline.py) implements loaders, splitters, sparse TF-IDF embeddings, an in-memory exact cosine vector store and proximity reranking. [Research agent](insurance/research.py) uses LangChain tool calls. The [fictional schedule](insurance/schedule.json) drives both searchable wording and arithmetic. No carrier terms, geographic hazard model or historical calibration are included.

## Original CSV Analysis Agent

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

Open the CSV page, usually `http://localhost:8501/CSV_Analysis`, and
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

