from fastembed import SparseTextEmbedding, TextEmbedding
from qdrant_client.models import (
    FieldCondition,
    Filter,
    Fusion,
    FusionQuery,
    MatchAny,
    MatchValue,
    Prefetch,
    SparseVector,
)

from ingest.index import COLLECTION_NAME, DENSE_MODEL, SPARSE_MODEL
from retrieval.query import parse_query
from retrieval.rerank import rerank


def build_filter(
    model: str | None,
    manufacturer: str | None,
    device_type: str | None = None,
) -> Filter | None:
    conditions = []

    if model:
        conditions.append(FieldCondition(key="doc_id", match=MatchValue(value=model)))

    if manufacturer:
        conditions.append(FieldCondition(key="manufacturer", match=MatchValue(value=manufacturer)))

    if device_type:
        conditions.append(FieldCondition(key="device_type", match=MatchValue(value=device_type)))

    if not conditions:
        return None

    return Filter(must=conditions)


def exact_code_lookup(
    client,
    error_code: str,
    model: str | None,
    device_type: str | None = None,
) -> list[dict]:
    code_filter = Filter(
        must=[
            FieldCondition(
                key="record_type",
                match=MatchAny(any=["table_row", "parameter_row"]),
            ),
            FieldCondition(key="error_codes", match=MatchValue(value=error_code)),
        ]
    )

    if model:
        code_filter.must.append(FieldCondition(key="doc_id", match=MatchValue(value=model)))

    if device_type and not model:
        code_filter.must.append(
            FieldCondition(key="device_type", match=MatchValue(value=device_type))
        )

    points, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=code_filter,
        limit=5,
        with_payload=True,
    )

    return [p.payload for p in points]


def search(
    client,
    query: str,
    model: str | None,
    manufacturer: str | None,
    device_type: str | None = None,
    k: int = 10,
    prefetch_k: int = 20,
    mode: str = "hybrid",
) -> list[dict]:
    dense_model = TextEmbedding(model_name=DENSE_MODEL)
    sparse_model = SparseTextEmbedding(model_name=SPARSE_MODEL)

    dense_vec = list(dense_model.embed([query]))[0].tolist()
    sparse_obj = list(sparse_model.embed([query]))[0]
    sparse_vec = SparseVector(
        indices=sparse_obj.indices.tolist(), values=sparse_obj.values.tolist()
    )

    filters = build_filter(model, manufacturer, device_type)

    if mode == "dense":
        results = client.query_points(
            collection_name=COLLECTION_NAME,
            query=dense_vec,
            using="dense",
            query_filter=filters,
            limit=k,
            with_payload=True,
        )

    elif mode == "bm25":
        results = client.query_points(
            collection_name=COLLECTION_NAME,
            query=sparse_vec,
            using="bm25",
            query_filter=filters,
            limit=k,
            with_payload=True,
        )

    else:
        results = client.query_points(
            collection_name=COLLECTION_NAME,
            prefetch=[
                Prefetch(query=dense_vec, using="dense", filter=filters, limit=prefetch_k),
                Prefetch(query=sparse_vec, using="bm25", filter=filters, limit=prefetch_k),
            ],
            query=FusionQuery(fusion=Fusion.RRF),
            limit=k,
            with_payload=True,
        )

    return [p.payload for p in results.points]


def _manufacturer_from_model(model: str) -> str | None:
    if model.startswith("sma_"):
        return "SMA"

    if model.startswith("fronius_"):
        return "Fronius"

    return None


def retrieve(
    client,
    query_text: str,
    device_type: str | None = None,
    model_hint: str | None = None,
) -> list[dict]:
    parsed = parse_query(query_text)
    effective_model = model_hint if model_hint is not None else parsed.get("model")
    effective_device_type = device_type if device_type is not None else parsed.get("device_type")

    if parsed["error_code"]:
        results = exact_code_lookup(
            client, parsed["error_code"], effective_model, effective_device_type
        )
        if results:
            return results

    results = search(
        client,
        query_text,
        effective_model,
        manufacturer=None,
        device_type=effective_device_type,
        k=30,
    )

    if not results and effective_model:
        manufacturer = _manufacturer_from_model(effective_model)
        results = search(
            client,
            query_text,
            model=None,
            manufacturer=manufacturer,
            device_type=effective_device_type,
            k=30,
        )
        for r in results:
            r["_manufacturer_fallback"] = True

    return rerank(query_text, results)
