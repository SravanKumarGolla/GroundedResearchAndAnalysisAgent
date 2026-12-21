# Commercial property retrieval study

**Use the semantic splitter for this packet.** It returned the complete supporting passage first for 19 of 21 questions. Reranking helped the fixed baseline on one question and made no measurable difference to the semantic results.

| Splitter | Rerank | Chunks | First hit | Hit@1 | Hit@3 | MRR@3 |
|---|---|---:|---:|---:|---:|---:|
| Fixed | Off | 17 | 16/21 | 76.19% | 85.71% | 0.810 |
| Fixed | On | 17 | 17/21 | 80.95% | 85.71% | 0.833 |
| Semantic | Off | 21 | 19/21 | 90.48% | 90.48% | 0.905 |
| Semantic | On | 21 | 19/21 | 90.48% | 90.48% | 0.905 |

## What changed

- Switching splitters without reranking increased Hit@1 by 14.29 percentage points. The fixed schedule window ends at the elevated flood rate of 3%. The next window contains the $75,000 minimum but drops the leading peril name. No individual fixed chunk contains the labeled span. Semantic splitting retains the clause.
- Reranking fixed windows increased Hit@1 by 4.76 points and MRR@3 by 0.024 before rounding. The wildfire roof and vent question moved from rank two to rank one. Neither strategy gained any additional top-three hits with reranking.
- Both configurations missed the TIV definition and the assigned hazard tiers in the top three. Schedule clauses repeat TIV, and the hazard question mentions Harbor Works while the assigned tiers are in a separate paragraph. Test acronym expansion and carrying document titles into each chunk on a new evaluation set.

## Reproduce

Run `python -m insurance.evaluate` from the project root. See [all 84 ranked results](results.csv) and [questions and labels](evaluate.py). Rank zero means the expected passage was absent from the top three.

The four fictional documents cover submission values, claims, review requirements and terms. Each query has one human-readable target source and contiguous span. Hit@k counts the fraction with a match in the first k passages. MRR@3 averages 1/rank for the first match with zero for misses. An answer assembled from adjacent fragments receives no credit.

Fixed windows contain 36 whitespace tokens with six overlapping. The semantic heuristic respects Markdown clauses, paragraph breaks and adjacent sentence vocabulary overlap (cosine threshold 0.12 on binary term sets). Long sentences fall back to fixed windows. The demo is mostly Markdown, so this primarily tests section boundaries.

Both runs fit sparse TF-IDF embeddings separately on their chunks. Cosine search returns up to ten positive matches. The optional second stage scores 30% cosine, 35% distinct indexed query term coverage and 35% best coverage within eight consecutive content words. It only reorders these candidates.

## Limits

This is a small development benchmark created with the fictional packet. It measures passage retrieval, not answer faithfulness, hazard prediction, pricing accuracy or underwriting outcomes. One question changes Hit@1 by 4.76 points. No blind test or production calibration was performed. For a pilot, separate policies by account and effective date, evaluate held-out endorsement conflicts and unanswerable questions, and have reviewers score citation support and referral errors separately.
