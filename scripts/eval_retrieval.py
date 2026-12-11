import csv
import json
import os
import subprocess
from datetime import UTC, datetime
from statistics import mean

from eval.metrics import mrr, recall_at_k, wrong_model_rate
from ingest.index import get_client
from retrieval.search import retrieve


def _run(questions: list[dict], client) -> dict:
    r5, r10, mrr_scores, wmr = [], [], [], []
    for q in questions:
        results = retrieve(client, q["question"], device_type=q.get("device_type"))
        r5.append(recall_at_k(results, q["gold_doc"], q["gold_page"], k=5))
        r10.append(recall_at_k(results, q["gold_doc"], q["gold_page"], k=10))
        mrr_scores.append(mrr(results, q["gold_doc"], q["gold_page"]))
        wmr.append(wrong_model_rate(results, q["gold_doc"]))
    return {
        "recall@5": round(mean(r5), 3),
        "recall@10": round(mean(r10), 3),
        "mrr": round(mean(mrr_scores), 3),
        "wrong_model_rate": round(mean(wmr), 3),
        "n": len(questions),
    }


def main():
    with open("eval/questions.jsonl") as f:
        all_questions = [json.loads(line) for line in f if line.strip()]

    client = get_client()

    # v1: original inverter questions (no device_type key in record)
    v1 = [q for q in all_questions if "device_type" not in q]
    # v2: explicit heat pump questions
    v2 = [q for q in all_questions if q.get("device_type") == "heat_pump"]
    traps = [q for q in all_questions if q.get("type") == "cross_device_trap"]

    print(
        f"Questions: {len(all_questions)} total, {len(v1)} v1 (inverter), "
        f"{len(v2)} v2 (heat pump), {len(traps)} cross-device traps"
    )

    combined = _run(all_questions, client)
    v1_metrics = _run(v1, client)
    v2_metrics = _run(v2, client)

    print(f"\n--- Combined ({combined['n']} questions) ---")
    print(f"recall@5: {combined['recall@5']:.3f}")
    print(f"recall@10: {combined['recall@10']:.3f}")
    print(f"mrr: {combined['mrr']:.3f}")
    print(f"wrong_model_rate: {combined['wrong_model_rate']:.3f}")

    print(f"\n--- v1 Inverter ({v1_metrics['n']} questions) ---")
    print(f"recall@5: {v1_metrics['recall@5']:.3f}")
    print(f"recall@10: {v1_metrics['recall@10']:.3f}")
    print(f"mrr: {v1_metrics['mrr']:.3f}")
    print(f"wrong_model_rate: {v1_metrics['wrong_model_rate']:.3f}")

    print(f"\n--- v2 Heat pump ({v2_metrics['n']} questions) ---")
    print(f"recall@5: {v2_metrics['recall@5']:.3f}")
    print(f"recall@10: {v2_metrics['recall@10']:.3f}")
    print(f"mrr: {v2_metrics['mrr']:.3f}")
    print(f"wrong_model_rate: {v2_metrics['wrong_model_rate']:.3f}")

    commit = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"]).decode().strip()
    row = {
        "date": datetime.now(tz=UTC).strftime("%Y-%m-%d"),
        "commit": commit,
        "recall@5": combined["recall@5"],
        "recall@10": combined["recall@10"],
        "mrr": combined["mrr"],
        "wrong_model_rate": combined["wrong_model_rate"],
        "v1_recall@10": v1_metrics["recall@10"],
        "v2_recall@10": v2_metrics["recall@10"],
    }

    csv_path = "eval/history.csv"
    write_header = not os.path.exists(csv_path)
    with open(csv_path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=row.keys())
        if write_header:
            writer.writeheader()
        writer.writerow(row)

    # save domain split for results.md generation
    domain_path = "eval/domain_metrics.json"
    with open(domain_path, "w") as f:
        json.dump(
            {
                "commit": commit,
                "date": row["date"],
                "v1": v1_metrics,
                "v2": v2_metrics,
                "combined": combined,
            },
            f,
            indent=2,
        )
    print(f"\nDomain metrics saved to {domain_path}")


if __name__ == "__main__":
    main()
