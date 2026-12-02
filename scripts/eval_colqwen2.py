"""Compare ColQwen2 vs current pipeline Recall@10 on figure questions.

Usage (after downloading colqwen2_index.pt from Kaggle):
    PYTHONPATH=. uv run python scripts/eval_colqwen2.py --index colqwen2_index.pt
"""

import argparse
import json
from pathlib import Path

import torch
from colpali_engine.models import ColQwen2, ColQwen2Processor

from eval.metrics import recall_at_k as rag_recall_at_k
from ingest.index import get_client
from retrieval.search import retrieve

MODEL_TO_DOC = {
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
}


def colqwen2_recall(
    index_path: Path,
    questions: list[dict],
    k: int = 10,
    filter_by_doc: bool = True,
) -> float:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Loading ColQwen2 model on {device}...")
    model = ColQwen2.from_pretrained(
        "vidore/colqwen2-v1.0",
        torch_dtype=torch.bfloat16,
        device_map=device,
    )
    processor = ColQwen2Processor.from_pretrained("vidore/colqwen2-v1.0")
    model.eval()

    data = torch.load(index_path, map_location="cpu")
    page_meta: list[dict] = data["meta"]
    page_embs: list[torch.Tensor] = data["embeddings"]
    print(f"Index: {len(page_meta)} pages")

    hits = 0
    for q in questions:
        batch = processor.process_queries([q["question"]]).to(device)
        with torch.no_grad():
            q_emb = model(**batch)

        if filter_by_doc:
            doc_id = MODEL_TO_DOC.get(q.get("model"))
            pairs = [(m, e) for m, e in zip(page_meta, page_embs) if m["doc_id"] == doc_id]
        else:
            pairs = list(zip(page_meta, page_embs))

        if not pairs:
            continue

        metas, embs = zip(*pairs)
        scores = processor.score_multi_vector(q_emb, list(embs))
        top_local = scores[0].topk(min(k, len(embs))).indices.tolist()

        hit = any(
            metas[i]["doc_id"] == q["gold_doc"] and metas[i]["page"] == q["gold_page"]
            for i in top_local
        )
        hits += int(hit)
        print(f"  {q['id']} {'HIT' if hit else 'MISS'} | gold: {q['gold_doc']} p.{q['gold_page']}")

    return hits / len(questions) if questions else 0.0


def current_pipeline_recall(questions: list[dict], k: int = 10) -> float:
    client = get_client()
    hits = 0
    for q in questions:
        results = retrieve(client, q["question"])
        hits += rag_recall_at_k(results, q["gold_doc"], q["gold_page"], k=k)
    return hits / len(questions) if questions else 0.0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--index", type=Path, help="colqwen2_index.pt from Kaggle (runs local inference)"
    )
    parser.add_argument(
        "--colqwen2-recall",
        type=float,
        metavar="R",
        help="Skip local inference; pass the Recall@k from the Kaggle notebook",
    )
    parser.add_argument("--k", type=int, default=10)
    args = parser.parse_args()

    if not args.index and args.colqwen2_recall is None:
        parser.error("Provide either --index (runs inference) or --colqwen2-recall (pre-computed)")

    with open("eval/questions.jsonl") as f:
        all_qs = [json.loads(line) for line in f if line.strip()]

    figure_qs = [q for q in all_qs if q["type"] == "figure_question"]
    print(f"Figure questions: {len(figure_qs)}\n")

    print("=== Current pipeline (BM25 + dense + reranker) ===")
    current_r = current_pipeline_recall(figure_qs, k=args.k)
    print(f"Recall@{args.k}: {current_r:.3f}\n")

    if args.colqwen2_recall is not None:
        colqwen2_r = args.colqwen2_recall
        print("=== ColQwen2 (pre-computed from Kaggle notebook) ===")
        print(f"Recall@{args.k}: {colqwen2_r:.3f}\n")
    else:
        print("=== ColQwen2 (filtered by doc_id) ===")
        colqwen2_r = colqwen2_recall(args.index, figure_qs, k=args.k, filter_by_doc=True)
        print(f"Recall@{args.k}: {colqwen2_r:.3f}\n")

    print("=== Summary ===")
    print(f"{'Pipeline':<35} {'Recall@' + str(args.k):>10}")
    print(f"{'Current (BM25+dense+reranker)':<35} {current_r:>10.3f}")
    print(f"{'ColQwen2 (filtered)':<35} {colqwen2_r:>10.3f}")
    delta = colqwen2_r - current_r
    winner = "ColQwen2" if delta > 0 else "Current pipeline"
    print(f"\n{winner} wins by {abs(delta):.3f} on figure_question subset.")


if __name__ == "__main__":
    main()
