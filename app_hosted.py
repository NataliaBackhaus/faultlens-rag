"""FaultLens RAG - Streamlit Cloud entry point.

Calls the pipeline directly (no FastAPI). Requires:
  GEMINI_API_KEY - Gemini 1.5 Flash API key
  QDRANT_URL     - Qdrant Cloud cluster URL
  QDRANT_API_KEY - Qdrant Cloud API key
"""

import os

import streamlit as st
from qdrant_client import QdrantClient

from generation.answer import generate_answer
from generation.gemini_client import GeminiClient
from generation.guard import (
    check_citations,
    should_abstain,
    unknown_code_abstain,
    wrong_model_abstain,
)
from retrieval.query import parse_query
from retrieval.search import retrieve

MODELS = [
    "SB 2000HF",
    "SB 2500HF",
    "SB 3000HF",
    "SB 3000TL",
    "SB 4000TL",
    "SB 5000TL",
    "Fronius Symo 10.0-3-M",
    "Fronius Symo 15.0-3-M",
    "Fronius Symo 17.5-3-M",
    "Fronius Symo 20.0-3-M",
    "Fronius Symo 24.0-3-M",
    "Other / free text",
]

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


@st.cache_resource
def _clients():
    qdrant = QdrantClient(
        url=os.environ["QDRANT_URL"],
        api_key=os.environ["QDRANT_API_KEY"],
    )
    llm = GeminiClient()  # uses GROQ_API_KEY internally
    return qdrant, llm


st.set_page_config(
    page_title="FaultLens",
    page_icon="⚡",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.title("⚡ FaultLens")
st.caption("Inverter fault assistant - ask in plain English or enter an event code.")
st.info(
    "Light version - runs with Groq API. Response time ~5-15 s. "
    "For the full local version with GPU and tracing see the "
    "[GitHub repo](https://github.com/NataliaBackhaus/faultlens-rag).",
    icon="ℹ️",
)

with st.form("ask_form"):
    model_choice = st.selectbox("Inverter model", MODELS)
    if model_choice == "Other / free text":
        model_value = st.text_input("Enter model name")
    else:
        model_value = model_choice

    question = st.text_input(
        "Question or event code",
        placeholder="e.g. Event 34  or  What does the red LED mean?",
    )
    submitted = st.form_submit_button("Ask", use_container_width=True, type="primary")

if submitted and question.strip():
    with st.spinner("Thinking..."):
        try:
            qdrant, llm = _clients()
            passages = retrieve(qdrant, question)
            rerank_scores = [p.get("_score", 0.0) for p in passages]

            if should_abstain(rerank_scores):
                st.warning(
                    "I could not find a reliable answer for this query in the available manuals. "
                    "Please check the event code and inverter model, or consult the full manual."
                )
                st.stop()

            doc_id = MODEL_TO_DOC.get(model_value)
            if wrong_model_abstain(passages, doc_id):
                st.warning(
                    "I could not find a reliable answer for this query in the available manuals. "
                    "Please check the event code and inverter model, or consult the full manual."
                )
                st.stop()

            parsed = parse_query(question)
            if unknown_code_abstain(qdrant, parsed.get("error_code"), doc_id):
                st.warning(
                    "I could not find a reliable answer for this query in the available manuals. "
                    "Please check the event code and inverter model, or consult the full manual."
                )
                st.stop()

            answer = generate_answer(llm, question, passages)
            answer = check_citations(answer, passages)
        except Exception as e:
            st.error(f"Error: {e}")
            st.stop()

    if answer.get("safety"):
        for warning in answer["safety"]:
            st.error(f"⚠️ {warning}")

    st.subheader(answer.get("diagnosis", ""))

    if answer.get("causes"):
        with st.expander("Possible causes", expanded=True):
            for cause in answer["causes"]:
                st.markdown(f"- {cause}")

    if answer.get("steps"):
        with st.expander("Resolution steps", expanded=True):
            for i, step in enumerate(answer["steps"], 1):
                st.markdown(f"**{i}.** {step}")

    if answer.get("citations"):
        st.divider()
        st.markdown("**Sources**")
        for cit in answer["citations"]:
            parts = cit.split()
            if len(parts) >= 3:
                ref, doc_id_cit, page_str = parts[0], parts[1], parts[2]
                st.caption(f"{ref} - {doc_id_cit} {page_str}")
