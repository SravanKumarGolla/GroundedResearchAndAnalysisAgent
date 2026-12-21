# AIR — Agentic Insurance Recommendation RAG

AIR helps commercial property underwriters review flood and wildfire submissions, check proposed deductibles against training guidelines and trace recommendations back to supporting documents.

| Screen | Question it answers | What you can take away |
|---|---|---|
| [Underwriting Decision Support](#underwriting-decision-support) | Can this account proceed, and what still needs verification? | Cited evidence, deductible calculations, outstanding actions and a human decision |
| [Portfolio Intelligence](#portfolio-intelligence) | Where are property exposure and open reserves concentrated? | Account comparisons, saved renewal decisions and a CSV export |
| [AI Performance & Evaluation](#ai-performance--evaluation) | Did the search find the right evidence, and did the answer use it faithfully? | Retrieval benchmarks, answer comparisons and response times |

**Scope.** AIR is a training application. The accounts, claims and underwriting rules are invented. The system supports human review and cannot bind coverage. Use training data only.

## Underwriting Decision Support

Choose **Account Review** for an existing renewal or **New Proposal** for a new submission.

### Account Review

The [renewal library](insurance/LIBRARY.md) contains 10 accounts and 50 documents. Each account has a submission, claims record, engineering inspection, draft policy schedule and underwriting review.

1. Select **HW-27 · Harbor Works** and open **Account Documents** to inspect the sources.
2. Choose a prompt under **Underwriting Guidance**, or ask *How is the flood deductible calculated, and what is holding up approval?*
3. Enable **Search the shared underwriting library** to search Pinecone. Choose a retrieval method, then enable **Prioritize the most relevant evidence** for reranking and **Draft an answer with references** for a cited response.
4. Select **Review Proposal for Approval**. Check the draft answer against **Supporting evidence**. When the agent runs follow-up searches, **Research queries** shows what it searched for.
5. Review **Decision**, **Terms**, **Claims** and **Readiness**. The dashboard checks figures across all five account documents. **Compare a what-if scenario** lets you explore different terms without changing the source records.

| Search option | How it works |
|---|---|
| Meaning only | Dense embeddings match similar concepts even when wording differs. |
| Keywords only | Sparse BM25 search matches specific words and identifiers. |
| Meaning and keywords | Hybrid search combines the two ranked lists using Reciprocal Rank Fusion. |

The shared search uses Pinecone's 1,024-dimensional `llama-text-embed-v2` embeddings and a separate BM25 index. Optional reranking uses `bge-reranker-v2-m3`. With shared search disabled, the app searches local copies using TF-IDF. LangChain tool calling lets the answer model retrieve additional passages when needed.

**Harbor Works example.** The [draft schedule](insurance/library/HW-27/HW-27-POL.md) applies 3% to $4 million in property value, subject to a $75,000 minimum. The resulting deductible is **$120,000**. The [underwriting review](insurance/library/HW-27/HW-27-UW.md) calls for specialist referral because the requested limit exceeds the draft limit and engineering evidence remains outstanding.

**Record the renewal decision.** Choose Approve, Approve with conditions, Refer or Decline. Enter the reviewer and rationale, then select **Save decision**. Download the underwriting report as a PDF or reopen it from **Decision history**. Reports downloaded before saving are drafts.

### New Proposal

Select Flood or Wildfire, choose **Try sample proposal** or upload a document, then click **Generate AI Insights**. The live activity panel shows completed steps, retrieval sources, follow-up activity and elapsed time. Expand the summary after completion to inspect the run.

| Sample proposal | Proposed | Required | Expected screening result |
|---|---:|---:|---|
| [Tideglass Pump Supply · Flood](insurance/samples/Flood-proposal.pdf) | $50,000 | $120,000 | **Defer** with a $70,000 shortfall and six outstanding checks |
| [Juniper Vale Instruments · Wildfire](insurance/samples/Wildfire-proposal.pdf) | $50,000 | $50,000 | **Recommend approval** pending human verification |

**How the assessment works**

1. **Read the submission.** The app extracts labelled fields from searchable PDFs or UTF-8 text up to 5 MB. Use one location, whole USD amounts and one field per line. Scanned files need OCR first.
2. **Apply the rules.** Python checks the declared peril, verified tier, values, sublimit, waiting period, loss history and mitigation controls against the [manual](insurance/manual.md) and [schedule](insurance/schedule.json). The required deductible is the greater of the fixed minimum and the scheduled percentage of building plus contents, rounded up to whole dollars. Business income is excluded.
3. **Flag missing evidence.** Local Ollama can suggest verbatim passages from the first 12,000 characters for missing fields. These suggestions require verification and cannot clear a failed check.
4. **Research comparable accounts.** The app retrieves relevant guidelines and up to two reviews matching the peril and verified tier. The model selects one related account and document type for a follow-up search. Earlier cases provide context only. They cannot set the applicant's terms.
5. **Explain the outcome.** Review guideline references, proposal page excerpts and AI-generated broker questions. If shared retrieval is unavailable or the returned passages fail verification, the app uses the local library. If AI generation fails, the rule-based assessment remains available.
6. **Record a human decision.** Defer or refer unresolved cases. Approval becomes available when the screening checks pass. New proposal decisions last for the current session only.

## Portfolio Intelligence

The portfolio aggregates the 10 renewal accounts. It displays one selected claim per account. New proposal uploads do not enter these totals.

| View | What to inspect |
|---|---|
| **Property exposure** | Compare declared property values across accounts and identify the largest exposures. |
| **Claims and reserves** | Compare paid amounts with outstanding reserves. Total incurred equals paid plus reserve for the selected claim. |
| **Decision history** | Inspect saved renewal decisions, reviewer notes and reports. |

The overview shows account count, declared property, open claims and reserves. The table separates the source file's review status from the latest saved human decision. An account without a saved decision appears as **Pending**. Select **Download portfolio figures** to export the table as CSV.

## AI Performance & Evaluation

Use **Retrieval benchmarks** to evaluate which passages were found. Use **Answer quality & speed** to evaluate how the model used them.

### Retrieval benchmarks

| Metric | Meaning |
|---|---|
| Hit@1 | Fraction of questions where the first passage contains the expected evidence from the correct source |
| Hit@3 | Fraction where any of the first three passages contains that evidence |
| MRR@3 | Mean reciprocal rank of the first correct passage. Ranks 1, 2 and 3 earn 1, ½ and ⅓. A miss earns zero. |

**Experiment 1 — Chunking and reranking.** The local study compares fixed windows of 36 whitespace tokens with six overlapping tokens against a semantic splitter that uses headings, paragraphs and sentence vocabulary overlap. It runs the same 21 labelled questions on four sample documents using TF-IDF and an optional local reranker.

| Strategy | Hit@1 | Hit@3 | MRR@3 |
|---|---:|---:|---:|
| Fixed | 76.19% | 85.71% | 0.810 |
| Fixed + rerank | 80.95% | 85.71% | 0.833 |
| Semantic | 90.48% | 90.48% | 0.905 |
| Semantic + rerank | 90.48% | 90.48% | 0.905 |

Semantic splitting improved first-position retrieval by **14.29 percentage points** over fixed splitting without reranking. Under **Inspect a question**, select *What is the minimum for elevated flood?* to inspect a clause split across fixed windows. Select *Which roof and vent controls apply to wildfire?* to see fixed-window reranking move the first correct result from second to first.

[Read the comparison report](insurance/REPORT.md) · [Review all 84 results](insurance/results.csv)

**Experiment 2 — Retrieval Strategy Performance — Pinecone.** The [saved benchmark](insurance/renewal-results.csv) compares four search methods on the same 10 account-specific questions. Each search is restricted to that account's documents.

| Method | Hit@1 | Hit@3 | MRR@3 |
|---|---:|---:|---:|
| BM25 | 70% | 100% | 0.833 |
| Dense | 80% | 100% | 0.867 |
| Hybrid | 80% | 100% | **0.883** |
| Hybrid + rerank | 80% | 100% | 0.867 |

The green row identifies the highest MRR@3. Hybrid led the saved run. Reranking slightly reduced its score. Select the Birch Relay Lodge question to see the expected roof evidence move from rank 2 to rank 3 after reranking. **Run renewal benchmark** refreshes the comparison using Pinecone quota.

Both studies use small training datasets and different retrieval systems. Compare methods within each study. A 100% Hit@3 means every test question had supporting evidence in the first three results. It does not establish that every generated answer was correct.

### Answer quality & speed

Select an account, enter a question and choose **Compare answers**. For example, ask *How is the proposed wildfire deductible calculated for Amber Coil Ceramics? Show the declared values, rate and minimum.*

- **Faithfulness and relevance** use RAGAS to assess whether claims follow from retrieved context and whether the answer addresses the question.
- **Citation support and claim checks** flag potentially unsupported statements for review. Expand the evidence beside each answer to verify the source.
- **Response time** separates retrieval, generation and other processing. Evaluation time is reported separately.
- **Suggested method** requires a fully supported answer, full faithfulness and citation support, positive relevance and a valid response time. Higher relevance wins, with faster responses breaking ties. A run can produce a tie or no suggestion.

The suggestion applies to that question. It can differ from the method with the best aggregate retrieval score. Download the full comparison as JSON to retain the evidence and scores.

## Running the application and managing data

Follow the [setup and launch instructions](README.md#run-locally). The shared library uses separate versioned Pinecone namespaces for renewal passages and guidelines. Indexing and live evaluations consume provider quota.

| Data | Storage and handling |
|---|---|
| Renewal decisions | Local SQLite database at `insurance/.reviews/decisions.sqlite3`, shared across sessions on the host. Reviewer names are self-reported. |
| New proposals | Session-only review. Raw uploads stay out of Pinecone. Local Ollama may inspect proposal text for missing fields. |
| Account Q&A and answer comparisons | Questions and retrieved excerpts may be processed by Pinecone and the configured model. Use training data only. |
| Benchmarks | Saved CSV files provide baseline results. A fresh Pinecone run updates the current session. |

For implementation details, see the [retrieval pipeline](insurance/cloud.py), [account research agent](insurance/research.py), [proposal research workflow](insurance/proposal_research.py), [dashboard](insurance/dashboard.py) and [answer evaluation](insurance/quality.py).
