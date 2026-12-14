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
from ingest.aliases import build_model_to_doc, load_aliases, resolve
from retrieval.query import parse_query
from retrieval.search import retrieve

MODEL_TO_DOC = build_model_to_doc()
_NORMALIZED_ALIASES = load_aliases()

INVERTER_MODELS = [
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
    "Other / free text",
]

HEAT_PUMP_MODELS = [
    "Vitocal 100-S",
    "Vitocal 200-S",
    "Vitocal 200-A",
    "Other / free text",
]

_DEVICE_TYPE_MAP = {
    "Inverter": "inverter",
    "Heat pump": "heat_pump",
    "Auto-detect": None,
}


@st.cache_resource
def _clients():
    qdrant = QdrantClient(
        url=os.environ["QDRANT_URL"],
        api_key=os.environ["QDRANT_API_KEY"],
    )
    llm = GeminiClient()
    return qdrant, llm


st.set_page_config(
    page_title="FaultLens",
    page_icon="⚡",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.title("⚡ FaultLens")
st.caption(
    "Fault assistant for inverters and heat pumps - ask in plain English or enter an error code."
)
st.info(
    "Light version - runs with Groq API. Response time ~5-15 s. "
    "For the full local version with GPU and tracing see the "
    "[GitHub repo](https://github.com/NataliaBackhaus/faultlens-rag).",
    icon="ℹ️",
)

with st.form("ask_form"):
    device_choice = st.radio(
        "Device type",
        options=["Auto-detect", "Inverter", "Heat pump"],
        horizontal=True,
    )
    device_type_value = _DEVICE_TYPE_MAP[device_choice]

    model_list = HEAT_PUMP_MODELS if device_choice == "Heat pump" else INVERTER_MODELS
    model_label = "Heat pump model" if device_choice == "Heat pump" else "Inverter model"
    model_choice = st.selectbox(model_label, model_list)
    if model_choice == "Other / free text":
        model_value = st.text_input("Enter model name")
    else:
        model_value = model_choice

    question = st.text_input(
        "Question or error code",
        placeholder="e.g. Event 34  or  EC 52 on Vitocal 100-S",
    )
    submitted = st.form_submit_button("Ask", use_container_width=True, type="primary")

if submitted and question.strip():
    with st.spinner("Thinking..."):
        try:
            qdrant, llm = _clients()
            doc_id = (
                MODEL_TO_DOC.get(model_value) or resolve(model_value, _NORMALIZED_ALIASES)
                if model_value
                else None
            )
            passages = retrieve(
                qdrant,
                question,
                device_type=device_type_value,
                model_hint=doc_id,
            )
            rerank_scores = [p.get("_score", 0.0) for p in passages]

            if should_abstain(rerank_scores):
                st.warning(
                    "I could not find a reliable answer for this query in the available manuals. "
                    "Please check the error code and model, or consult the full manual."
                )
                st.stop()

            if wrong_model_abstain(passages, doc_id):
                st.warning(
                    "I could not find a reliable answer for this query in the available manuals. "
                    "Please check the error code and model, or consult the full manual."
                )
                st.stop()

            parsed = parse_query(question)
            if unknown_code_abstain(qdrant, parsed.get("error_code"), doc_id):
                st.warning(
                    "I could not find a reliable answer for this query in the available manuals. "
                    "Please check the error code and model, or consult the full manual."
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
