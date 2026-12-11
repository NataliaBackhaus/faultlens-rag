"""FaultLens RAG - FastAPI service."""

import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response

from api.models import AskRequest, AskResponse, Citation, FeedbackRequest
from api.page_image import PAGES_DIR, annotate_page
from feedback.store import save_feedback
from generation.answer import generate_answer
from generation.guard import (
    check_citations,
    should_abstain,
    unknown_code_abstain,
    wrong_model_abstain,
)
from generation.llm_client import OllamaClient
from ingest.index import get_client
from retrieval.query import parse_query
from retrieval.search import retrieve
from tracing.setup import configure_tracing, tracer

SPACE_MODE = bool(os.getenv("SPACE_MODE"))

# MODEL_TO_DOC maps the human-readable model name from the request to the
# doc_id used inside Qdrant - needed by wrong_model_abstain.
MODEL_TO_DOC: dict[str, str] = {
    "SB 2000HF": "sma_sunnyboy_hf_2-3kw",
    "SB 2500HF": "sma_sunnyboy_hf_2-3kw",
    "SB 3000HF": "sma_sunnyboy_hf_2-3kw",
    "SB 3000TL": "sma_sunnyboy_tl_3-5kw",
    "SB 4000TL": "sma_sunnyboy_tl_3-5kw",
    "SB 5000TL": "sma_sunnyboy_tl_3-5kw",
    "Fronius Symo 10.0-3-M": "fronius_symo_10-20kw",
    "Fronius Symo 15.0-3-M": "fronius_symo_10-20kw",
    "Fronius Symo 17.5-3-M": "fronius_symo_10-20kw",
    "Fronius Symo 20.0-3-M": "fronius_symo_10-20kw",
    "Fronius Symo 24.0-3-M": "fronius_symo_10-20kw",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not SPACE_MODE:
        configure_tracing()
    app.state.qdrant = get_client()
    if SPACE_MODE:
        from generation.gemini_client import GeminiClient

        app.state.llm = GeminiClient()
    else:
        app.state.llm = OllamaClient()
    yield


app = FastAPI(title="FaultLens RAG", version="0.1.0", lifespan=lifespan)


@app.get("/pages/{doc_id}/{page}", response_class=Response)
def get_page(
    doc_id: str,
    page: int,
    bbox: str | None = Query(
        default=None,
        description="Bounding box as 'x0,y_top,x1,y_bottom' in PDF points. "
        "When present, the region is highlighted in red.",
    ),
):
    """Return the rendered page PNG, optionally annotated with a bbox rectangle."""
    if bbox is not None:
        try:
            coords = [float(v) for v in bbox.split(",")]
        except ValueError:
            raise HTTPException(status_code=422, detail="bbox must be four comma-separated floats")
        if len(coords) != 4:
            raise HTTPException(status_code=422, detail="bbox must contain exactly four values")
        try:
            image_bytes = annotate_page(doc_id, page, coords)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        return Response(content=image_bytes, media_type="image/jpeg")

    path: Path = PAGES_DIR / doc_id / f"{page:04d}.png"
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Page image not found: {path}")
    return FileResponse(path, media_type="image/png")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, request: Request):
    qdrant = request.app.state.qdrant
    llm = request.app.state.llm
    trace_id = str(uuid.uuid4())

    with tracer.start_as_current_span("ask") as root:
        root.set_attribute("faultlens.trace_id", trace_id)
        root.set_attribute("faultlens.question", body.question)
        root.set_attribute("faultlens.model", body.model or "")

        with tracer.start_as_current_span("retrieve") as span:
            passages = retrieve(qdrant, body.question, device_type=body.device_type)
            rerank_scores = [p.get("_score", 0.0) for p in passages]
            span.set_attribute("retrieval.passages", len(passages))
            top_score = round(rerank_scores[0], 4) if rerank_scores else 0.0
            span.set_attribute("retrieval.top_score", top_score)

        if should_abstain(rerank_scores):
            root.set_attribute("faultlens.abstained", True)
            root.set_attribute("faultlens.abstain_reason", "low_score")
            return AskResponse(
                trace_id=trace_id,
                abstained=True,
                diagnosis="",
                causes=[],
                steps=[],
                safety=[],
                citations=[],
            )

        doc_id = MODEL_TO_DOC.get(body.model)
        if wrong_model_abstain(passages, doc_id):
            root.set_attribute("faultlens.abstained", True)
            root.set_attribute("faultlens.abstain_reason", "wrong_model")
            return AskResponse(
                trace_id=trace_id,
                abstained=True,
                diagnosis="",
                causes=[],
                steps=[],
                safety=[],
                citations=[],
            )

        parsed = parse_query(body.question)
        if unknown_code_abstain(qdrant, parsed.get("error_code"), doc_id):
            root.set_attribute("faultlens.abstained", True)
            root.set_attribute("faultlens.abstain_reason", "unknown_code")
            return AskResponse(
                trace_id=trace_id,
                abstained=True,
                diagnosis="",
                causes=[],
                steps=[],
                safety=[],
                citations=[],
            )

        with tracer.start_as_current_span("generate") as span:
            span.set_attribute("llm.model", llm.text_model)
            answer = generate_answer(llm, body.question, passages)

        with tracer.start_as_current_span("check_citations") as span:
            answer = check_citations(answer, passages)
            span.set_attribute("citations.count", len(answer.get("citations", [])))

        root.set_attribute("faultlens.abstained", False)

    citations = []
    for c in answer["citations"]:
        parts = c.split()
        ref = parts[0]
        cit_doc_id = parts[1]
        page = int(parts[2].replace("p.", ""))
        citations.append(
            Citation(
                ref=ref,
                doc_id=cit_doc_id,
                page=page,
                page_image_url=f"/pages/{cit_doc_id}/{page}",
            )
        )

    return AskResponse(
        trace_id=trace_id,
        abstained=False,
        diagnosis=answer["diagnosis"],
        causes=answer["causes"],
        steps=answer["steps"],
        safety=answer["safety"],
        citations=citations,
    )


@app.post("/feedback", status_code=204)
def feedback(body: FeedbackRequest):
    if body.vote not in ("up", "down"):
        raise HTTPException(status_code=422, detail="vote must be 'up' or 'down'")
    save_feedback(body.trace_id, body.question, body.vote)
