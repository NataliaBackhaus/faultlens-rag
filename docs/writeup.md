# Four Engineering Decisions That Made FaultLens RAG Work

*Natalia Backhaus - November 2026*

---

Standard RAG tutorials start with a PDF, split it into 500-character chunks, embed them, and call it
done. That approach failed completely on solar inverter manuals, and fixing it taught me more about
retrieval engineering than any course I have taken. This post covers the four decisions that moved
the system from a recall@10 of 0.14 to 0.52 - and why each one matters for anyone building RAG on
technical documentation.

## 1. Tables as records, not as text blobs

The first problem I hit was that error-code lookup was completely broken. A question like "What does
Event 34 mean on the SB 2500HF?" should be easy: the answer is in a table on page 68 of the SMA
manual. But my initial pipeline split the PDF into chunks of roughly 500 characters, which meant a
50-row event table became either one enormous chunk or several chunks that each cut across rows
arbitrarily. The embedding of a half-row string like "34 | DC overvol..." is meaningless.

The fix was to treat each table row as an individual document. Docling (the PDF parser I used)
extracts tables as structured objects with headers and cells. I wrote a chunker that takes each row,
prefixes it with the column headers, and stores it as a single record:

```
Event 34 | Cause: DC input voltage too high | Action: Disconnect PV array immediately
```

This is the same principle as row-level indexing in a database: you query a row, not the whole table.
The embedding of a complete, self-contained row is meaningful and retrievable.

The impact was visible immediately in the sprint 04 metrics: wrong_model_rate dropped from 1.0 to 0.4
and recall@10 jumped from 0.31 to 0.51 once I fixed the row indexing alongside the model filter bug
I describe next. Without structured chunks, BM25 and dense retrieval both fail - there is nothing
coherent to match against.

## 2. The model filter: never serve a fix for the wrong inverter

The second problem was more dangerous from a product perspective. If an installer asks about an error
on their SMA SB 2500HF and the system returns a fix from the Fronius Symo manual, they might follow
the wrong procedure on a live electrical installation.

My first implementation had no model isolation: the dense index held passages from all three manuals
and retrieval returned the highest-scoring passages regardless of which manual they came from. The
wrong_model_rate metric (the fraction of wrong-model queries that the system answered instead of
refusing) started at 1.0 - it never refused once.

The solution has two layers. First, every chunk carries a `doc_id` field (`sma_sunnyboy_hf_2-3kw`,
`sma_sunnyboy_tl_3-5kw`, `fronius_symo_10-20kw`) and the retrieval step filters by this field for
the dense search. This prevents the dense encoder from even seeing passages from other manuals.

Second, a guard function (`wrong_model_abstain`) checks the retrieved passages after reranking. If
the top passages do not belong to the queried model's doc_id, the system abstains and returns an
explicit "I cannot find a reliable answer for this query" message rather than a potentially dangerous
wrong answer.

This guard is imperfect - abstain recall on the 100-question eval set is 0.34, meaning the system
still answers about two thirds of wrong-model queries because the reranker scores plausible-looking
passages too highly. But abstain precision is 1.0: when it does refuse, it is always correct. I
chose to bias toward precision over recall because a false refusal (annoying) is much safer than a
false answer (dangerous) in this domain.

## 3. VLM captions turn figures into searchable text

About 15 percent of the eval questions require information from figures: LED charts showing what each
combination of indicator states means, wiring diagrams, installation position drawings. A naive RAG
pipeline that only indexes text would score 0 on all of these.

My approach was to caption every figure during ingestion using Qwen2.5-VL 7B, a small vision-language
model that runs locally via Ollama. For each figure extracted by Docling, I send the image to the
VLM with the prompt: "Describe this figure from a solar inverter technical manual in detail. Include
all text, labels, symbols, and their relationships." The resulting description is stored as a chunk
alongside the prose and table-row chunks, with the same doc_id and page metadata.

For example, the LED status chart on page 47 of the SMA HF manual - which shows seven rows of LED
state combinations and their meanings - becomes a paragraph of text that the BM25 and dense indexes
can match against. A question about "LED behaviour when an error persists" retrieves this chunk.

The VLM batch took about 15-20 minutes to run on my local GPU (AMD RX 6750 XT, Qwen2.5-VL at around
75 tokens/s via ROCm). No cloud GPU was needed, which mattered because the budget for this project
is zero.

The tradeoff is caption quality. The VLM occasionally hallucinates minor details or misreads small
text in diagrams. I did not evaluate caption accuracy systematically, so the 0.86 faithfulness score
I report is an upper bound on how reliable the figure answers actually are. This is the main open
risk in the current system.

## 4. What the retrieval ablation actually showed

I ran a systematic ablation across five configurations on 100 questions (50 error-code lookups,
15 figure questions, 20 wrong-model traps, 15 unanswerable questions). The results surprised me.

The 35 wrong-model and unanswerable questions have no gold document - they test the abstain
behavior, not retrieval. By definition they always contribute Recall=0, so I report both metrics:
Recall@10 on all 100 questions and Recall@10 on the 65 answerable questions only.

| Configuration | Recall@10 (all 100) | Recall@10 (65 answerable) | MRR |
|---|---|---|---|
| Dense only (bge-base-en-v1.5) | 0.200 | 0.308 | 0.089 |
| BM25 only | 0.320 | 0.492 | 0.117 |
| Hybrid BM25 + dense (k=20) | 0.260 | 0.400 | 0.112 |
| Hybrid + bge-reranker-base | 0.520 | 0.800 | 0.438 |

BM25 outperformed dense retrieval by 60 percent on recall@10. The reason is domain-specific: error
codes are exact lexical tokens. "Event 34", "Waiting time active", "Insulation resistance fault" are
strings that appear verbatim in both the query and the manual. BM25's term-frequency matching finds
them directly. The dense encoder has to bridge a semantic gap between a natural-language question and
a terse table-row string, and it does not always succeed.

Hybrid retrieval (Reciprocal Rank Fusion of BM25 and dense) performed worse than BM25 alone at every
prefetch budget. The dense signal added noise that diluted the BM25 signal. I expected hybrid to win,
so this was the most counterintuitive finding of the project. It suggests that domain-specific
vocabulary matters more than semantic generalization for retrieval on technical manuals.

The reranker (bge-reranker-base, a cross-encoder) was the single largest improvement: it raised
Recall@10 from 0.26 to 0.52 (all questions) and from 0.40 to 0.80 (answerable questions), while
nearly quadrupling MRR from 0.11 to 0.44. The cross-encoder reads the full (query, passage) pair
jointly, which allows it to detect subtle matches - a question about "overtemperature" and a passage
about "heat dissipation" - that BM25 alone would miss. The two-stage pipeline (fast BM25 for
candidates, expensive cross-encoder for reranking) is slower than BM25 alone but the quality
improvement is worth it. The final pipeline retrieves the correct passage in 80% of answerable
questions.

For answer quality, a local Qwen2.5 3B judge scored faithfulness at 0.88 and correctness at 0.88.
Citation accuracy rose from 0.40 to 0.69 after a prompt architecture fix: the model now outputs
only a passage index ([1], [2]) and the server resolves it to doc_id and page from metadata.
Abstain recall rose from 0.34 to 0.51 after adding a deterministic lookup that checks whether the
queried error code exists in the index before calling the LLM.

A word on judge reliability: I validated the 3B judge on 65 labelled examples and compared it
against a larger judge (Groq 27B). Both showed weak agreement with human labels - the 3B at 50%
and the 27B at 43%, both near random. The root cause is a rubric gap: the judges accept an answer
if the main diagnosis is correct, while human reviewers also require the recommended action. I
would fix this in v1.1 with an explicit rubric (diagnosis correct AND action present), which would
make the judge reliable enough to track in CI. The LLM-judged faithfulness and correctness numbers
should be read as directional estimates, not precise measurements.

## 5. ColQwen2 visual retrieval: a hypothesis that did not hold

After completing the pipeline, I ran one more experiment. The figure-question results (Recall@10 =
0.80 on answerable questions overall) looked good, but I suspected caption-based indexing was a
weak point: the VLM occasionally hallucinates minor details, and a figure whose caption misses a
key term will never be retrieved. ColQwen2 - a late-interaction visual retrieval model from the
ColPali family - offered an alternative: skip parsing entirely, embed each page image as a grid of
~900 patch vectors, and score queries using MaxSim (the same token-level operation ColBERT uses
for text).

I indexed all 246 pages in a Kaggle GPU notebook (~15 minutes on a P100) and evaluated on the 15
figure questions:

| Pipeline | Recall@10 (15 figure questions) | Recall@10 (13 answerable) |
|---|---|---|
| BM25 + dense + reranker (current) | **0.533** | **0.615** |
| ColQwen2 (doc_id filter) | 0.467 | 0.538 |

The current pipeline won. The gap is 0.066 overall and 0.077 on answerable questions.

The reason is domain-specific. Inverter manuals are text-heavy even in their figures: LED status
tables list event numbers and descriptions in small print, wiring diagrams are labelled with
terminal names, and installation drawings carry numbered callouts. The VLM caption picks up this
text, and BM25 finds it by exact match. ColQwen2 is better suited to documents where figures are
genuinely visual - scientific charts, medical images, architectural drawings - where there is no
text to match against.

One result was not what I expected: unfiltered ColQwen2 (all 246 pages competing) gave the same
recall as filtered (pages restricted to the queried model's manual). The model retrieved from the
correct manual without any explicit filter. This suggests the visual style of each manual is
distinctive enough that the patch embeddings carry model identity information implicitly.

The experiment is worth documenting because it shows the limits of a general hypothesis. ColQwen2
is a strong retrieval model for many domains; it is just not a better choice than lexical retrieval
for text-dense technical manuals.

## What I would do next

The two metrics I would prioritize for v1.1 are abstain recall (currently 0.51, up from 0.34) and
judge reliability.

For abstain recall, the fix is calibrating the score threshold using the wrong-model and unanswerable
questions in the eval set as a held-out calibration set. The current threshold is a constant I chose
by inspection; a threshold tuned on labelled examples would likely recover most of the remaining gap
without hurting precision (currently 1.00).

For judge reliability, the fix is an explicit two-part rubric: (1) is the diagnosis correct? (2) is
the recommended action present? A judge that checks both parts separately would agree with human
reviewers far more consistently than the current open-ended prompt, and would be reliable enough to
track regressions in CI.

For v2, the plan is to extend the system to Viessmann heat pump manuals, which are available in both
German and English. The chunker, retrieval, and reranker are language-agnostic; the main engineering
work is adding a language detection step and ensuring the model filter handles bilingual queries
correctly.

---

*FaultLens RAG is open-source. Code and eval results:
[github.com/NataliaBackhaus/faultlens-rag](https://github.com/NataliaBackhaus/faultlens-rag)*
