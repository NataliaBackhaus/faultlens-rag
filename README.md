# FaultLens RAG: multimodal troubleshooting for solar inverters

[![CI](https://github.com/NataliaBackhaus/faultlens-rag/actions/workflows/ci.yml/badge.svg)](https://github.com/NataliaBackhaus/faultlens-rag/actions/workflows/ci.yml)

[Demo video](https://youtu.be/OmdQ9u8A7Rw) - three cases: code lookup, figure question, wrong-model abstain | [Live demo](https://faultlens-rag-ms5kbpsttbzcazvgxrzjgd.streamlit.app) (light version, Gemini API)

A solar installer calls the help desk to decode an error code flashing on a rooftop inverter.
Manufacturer manuals run to 300 pages, mix text with wiring diagrams and LED charts, and differ
between firmware versions - so the right answer is buried, and the wrong answer means a dangerous
reattempt on the roof. FaultLens RAG takes the inverter model and error code, searches three
indexed manuals (including figures), and returns the diagnosis with the exact page cited.

v1 covers SMA Sunny Boy HF/TL and Fronius Symo inverters (English manuals). v2 adds Viessmann
Vitocal heat pumps (English manuals). The entire stack is free and open-source. The local version needs no API keys; the hosted demo uses a free Groq API key.

---

## Results

Eval set: 100 questions across four categories - code lookup, figure questions, wrong-model traps,
and unanswerable queries. The 35 wrong-model and unanswerable questions have no gold document and
contribute Recall=0 by definition (they test the abstain behavior, not retrieval). Metrics are
reported both ways for transparency.

### Retrieval ablation

| Configuration | Recall@10 (all 100) | Recall@10 (65 answerable) | MRR |
|---|---|---|---|
| BM25 only | 0.320 | 0.492 | 0.117 |
| Dense only (bge-base-en-v1.5) | 0.200 | 0.308 | 0.089 |
| Hybrid BM25 + dense (k=20) | 0.260 | 0.400 | 0.112 |
| **Hybrid + bge-reranker-base** | **0.520** | **0.800** | **0.438** |

The final pipeline retrieves the correct passage in 80% of answerable questions. BM25 beats dense
on this domain because error codes are exact lexical tokens ("Event 34", "Waiting time active").
The cross-encoder reranker doubles Recall@10 and nearly quadruples MRR - the single largest
improvement in the pipeline.

### Answer quality (Qwen2.5 3B judge, 160 questions, 2026-12-11)

| Metric | Value |
|---|---|
| Faithfulness | 0.919 |
| Correctness | 0.919 |
| Citation accuracy | 0.739 |
| Abstain precision | 1.000 |
| Abstain recall (overall) | 0.367 |
| Abstain recall - v1 wrong-model traps | 18/20 = 0.90 |
| Abstain recall - v2 wrong-model traps | 0/10 = 0.00 |
| Abstain recall - unanswerable | 0/19 = 0.00 |

The v1 wrong-model guard works well (0.90): `unknown_code_abstain` extracts the SMA/Fronius
event code from the question, checks whether it exists in the requested model's index, and
refuses when it does not. The v2 guard fires 0% because the error-code regex does not yet
match heat pump code formats (EC 51, PC 40, FL14, etc.), so `unknown_code_abstain` receives
`error_code=None` and skips the check. The overall abstain recall drop from 0.51 to 0.37
reflects this gap, not a regression in v1 behavior.

**Judge reliability caveat.** Faithfulness and correctness are scored by the same Qwen2.5 3B
that generates the answers. Validation on 65 labelled examples shows the 3B judge agrees with
human labels only 50% of the time. These metrics should be treated as directional, not precise.

Full report with sprint-by-sprint evolution: [`docs/results.md`](docs/results.md).

---

## Architecture

```
Installer query                      3 manuals (SMA HF, SMA TL, Fronius Symo)
  model + error code                   Docling parsing: prose, table rows, figures
        |                                        |
        v                                        v
  [BM25 + dense via Qdrant, prefetch k=20]  <---
        |
        v
  [bge-reranker-base cross-encoder]   -- re-ranks to top 5
        |
        v
  [Qwen2.5 3B via Ollama]             -- structured JSON output (diagnosis, causes, steps, safety, citations)
        |
        v
  [Guard]  wrong-model filter + low-score abstain
        |
        v
  Response: diagnosis + causes + fix steps + cited page image
```

### Key design decisions

**Two-stage retrieval.** BM25 generates candidates fast (lexical match on error codes);
the cross-encoder reranks with full (query, passage) attention. Skipping the reranker cuts
Recall@10 in half.

**Multimodal ingestion.** Docling extracts tables as structured rows and captions figures with
Qwen2.5-VL, so answers inside LED charts and wiring diagrams are searchable as text.

**Model-scoped index.** Each chunk carries a `doc_id` (e.g. `sma_sunnyboy_hf_2-3kw`). The
retrieval filter and a wrong-model guard prevent a fix from one manual appearing for a different
inverter model.

**Local-first, free.** Ollama serves both the vision model (ingestion) and the text model
(generation) on the development GPU. No API key is required at any point.

---

## Quick start

Prerequisites: Docker, Ollama with `qwen2.5:3b` pulled, `uv` for Python.

```bash
# 1. Clone and start Qdrant
git clone https://github.com/NataliaBackhaus/faultlens-rag && cd faultlens-rag
docker compose up -d qdrant

# 2. Pull the LLM
ollama pull qwen2.5:3b

# 3. Start the FastAPI service
PYTHONPATH=. uv run uvicorn api.server:app --port 8000

# 4. Start the Streamlit UI (second terminal)
uv run streamlit run ui/app.py --server.headless true

# 5. Run the test suite
uv run pytest
```

The UI opens at `http://localhost:8501`. OpenAPI docs are at `http://localhost:8000/docs`.

> Note: manuals are not included (copyright). Run `make download` to fetch them locally before
> ingesting. The index is not included in the repo for the same reason.

---

## Observability

Query tracing with OpenTelemetry and Arize Phoenix. Each `/ask` request emits a span tree:
`ask` (root) > `retrieve` > `generate` > `check_citations`, with attributes like
`retrieval.top_score`, `llm.model`, and `faultlens.abstained`.

```bash
docker compose up -d phoenix
```

Phoenix UI at `http://localhost:6006`.

![Arize Phoenix trace showing ask, retrieve, generate and check_citations spans](docs/phoenix_trace.png)

---

## Stack

| Layer | Tool | Why |
|---|---|---|
| Ingestion | Docling + Qwen2.5-VL 7B | Multimodal PDF parsing (figures, tables, prose) |
| Embedding | FastEmbed bge-base-en-v1.5 + BM25 | Hybrid retrieval; BM25 wins on error codes |
| Vector store | Qdrant | Local Docker; free; supports hybrid search |
| Reranker | bge-reranker-base | Cross-encoder; biggest single Recall gain |
| Generation | Qwen2.5 3B via Ollama | Free, local, instruction-tuned, structured JSON |
| API | FastAPI | Typed, easy to test |
| UI | Streamlit | Rapid prototype, feedback capture |
| Eval | Ragas + local judge | No OpenAI; Qwen2.5 3B as judge (see judge caveat in Results) |
| Tracing | OpenTelemetry + Arize Phoenix | Span tree per query, free local instance |

Local hardware: Intel Core i5-14600K, 15 GB RAM, AMD Radeon RX 6750 XT (12 GB VRAM).
Measured: qwen2.5:3b at 60-134 tokens/s, qwen2.5vl:7b at ~75 tokens/s via ROCm.

---

## What is next

- Improve retrieval within the inverter domain (SMA vs Fronius wrong-model confusion)
- Extend the error-code regex to cover heat pump code formats (EC, PC, LC, PH, FL, EL) so the v2 wrong-model guard fires
- Cross-encoder fine-tuning on domain-specific (query, passage) pairs

---

## How this was built

I built FaultLens RAG with Claude Code as an AI collaborator in two roles:

- **Architect:** Claude evaluated architecture options (two-stage retrieval,
  model-scoped index, local-first stack); I made the final calls.
- **Scrum Master:** Claude organized the work into one-week sprints, running
  planning, standups and reviews, keeping the backlog in sync with Vikunja and
  enforcing the Definition of Done.

I wrote the implementation, built and labeled the 100-question eval set, ran
the ablations and debugged the failures they exposed. Commits Claude
co-authored are marked as such.

The evaluation changed parts of the original plan: hybrid retrieval was
expected to win, but BM25 alone beat it - error codes are exact lexical tokens,
so semantic generalization adds noise. The reranker turned out to be the
biggest single gain, doubling Recall@10 on its own.

Sprint log: [`docs/sprint-log.md`](docs/sprint-log.md)

---

## Data and copyright

Manufacturer manuals are copyrighted by their respective owners and are not included in this
repository. Run `make download` to fetch them locally.
