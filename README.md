# FaultLens RAG: multimodal troubleshooting for solar installers

[![CI](https://github.com/NataliaBackhaus/faultlens-rag/actions/workflows/ci.yml/badge.svg)](https://github.com/NataliaBackhaus/faultlens-rag/actions/workflows/ci.yml)

**Multimodal RAG copilot that diagnoses solar inverter error codes from technical manuals, and cites the page.**

An installer types a model and an error code; FaultLens RAG returns the diagnosis, likely causes, the fix and the exact manual page, including answers hidden in wiring diagrams and LED charts. Answers are filtered by model and firmware, so a fix for one inverter is never served for another.

- v1: SMA and Fronius inverters (English manuals)
- v2: Viessmann heat pumps
- 100% free and open-source stack: Docling, Qwen2.5-VL via Ollama, Qdrant, FastEmbed, FastAPI, Streamlit, Ragas, Arize Phoenix

Status: in development. Results, architecture diagram and demo video will appear here as the sprints land.

## Local hardware

Development machine: Intel Core i5-14600K · 15 GB RAM · AMD Radeon RX 6750 XT (12 GB VRAM)

Measured inference speed (Ollama, GPU via ROCm):

| Model | Task | Tokens/s |
|-------|------|----------|
| qwen2.5:3b | Text generation | ~60–134 |
| qwen2.5vl:7b | Vision + text | ~75 |

At 75 tokens/s, describing ~500 figures takes roughly 15-20 minutes locally - no Kaggle GPU needed for ingestion.

## Running the service

Prerequisites: Docker (for Qdrant) and Ollama with `qwen2.5:3b` pulled.

```bash
# 1. Start Qdrant
docker compose up -d qdrant

# 2. Start the FastAPI service (port 8000)
PYTHONPATH=. uv run uvicorn api.server:app --port 8000

# 3. Start the Streamlit UI (port 8501, in a second terminal)
uv run streamlit run ui/app.py

# Export thumbs-down feedback as draft eval questions
make feedback
```

The OpenAPI docs are available at http://localhost:8000/docs.

To start Arize Phoenix for query tracing (optional, port 6006):

```bash
docker compose up -d phoenix
```

![Arize Phoenix trace showing ask, retrieve, generate and check_citations spans](docs/phoenix_trace.png)

## Data and copyright

Manufacturer manuals are copyrighted by their respective owners and are not included in this repository. Run `make download` to fetch them locally.
