"""Compare small vs large judge agreement with human labels.

Reads eval/judge_handcheck.csv (human-labelled verdicts) and runs both
the small judge (Qwen2.5 3B via Ollama) and the large judge (Groq 27B)
on each stored gold/generated pair. Reports % agreement with human label
for each judge and writes eval/judge_comparison.csv.

The comparison is fully offline from the handcheck CSV - no Qdrant needed.

Usage:
    PYTHONPATH=. uv run python scripts/judge_comparison.py
    GROQ_API_KEY=<key> PYTHONPATH=. uv run python scripts/judge_comparison.py
"""

import csv
import json
import os
import time
from pathlib import Path

HANDCHECK_PATH = Path("eval/judge_handcheck.csv")
QUESTIONS_PATH = Path("eval/questions.jsonl")
COMPARISON_PATH = Path("eval/judge_comparison.csv")

JUDGE_PROMPT = """You are evaluating a solar inverter troubleshooting assistant.

Question: {question}
Reference answer (from the manual): {gold_answer}
Generated answer: {generated}

Does the generated answer capture the same key facts as the reference answer?
Answer on a single line: CORRECT: YES or CORRECT: NO"""


def load_handcheck() -> list[dict]:
    with open(HANDCHECK_PATH) as f:
        return list(csv.DictReader(f))


def load_questions_by_id() -> dict[str, dict]:
    questions: dict[str, dict] = {}
    with open(QUESTIONS_PATH) as f:
        for line in f:
            if line.strip():
                q = json.loads(line)
                questions[q["id"]] = q
    return questions


def judge_correct(llm, question: str, gold: str, generated: str) -> bool:
    prompt = JUDGE_PROMPT.format(question=question, gold_answer=gold, generated=generated)
    response = llm.generate(prompt)
    return "CORRECT: YES" in response.upper()


def compute_agreement(human_verdicts: list[bool], judge_verdicts: list[bool]) -> float:
    if not human_verdicts:
        return 0.0
    return sum(h == j for h, j in zip(human_verdicts, judge_verdicts)) / len(human_verdicts)


def main() -> None:
    handcheck = load_handcheck()
    questions = load_questions_by_id()

    evaluable = [
        r
        for r in handcheck
        if r["judge_correct"] not in ("N/A", "") and r.get("abstained", "False") == "False"
    ]

    print(f"Handcheck set: {len(handcheck)} total, {len(evaluable)} evaluable")
    if len(evaluable) < 50:
        print(
            f"WARNING: only {len(evaluable)} evaluable examples. "
            "Run scripts/eval_answers.py --dump-handcheck to expand to 50+."
        )

    from generation.llm_client import OllamaClient

    small_llm = OllamaClient()

    large_llm = None
    groq_key = os.getenv("GROQ_API_KEY")
    if groq_key:
        from generation.gemini_client import GeminiClient

        large_llm = GeminiClient()
        print("Large judge: Groq qwen/qwen3.8-27b")
    else:
        print("GROQ_API_KEY not set - running small judge only")

    rows_out = []

    for i, row in enumerate(evaluable, 1):
        q = questions.get(row["id"])
        if not q:
            print(f"  [{i}] {row['id']} not in questions.jsonl, skipping")
            continue

        print(f"  [{i}/{len(evaluable)}] {row['id']} ({row['type']})")

        small_v = judge_correct(small_llm, q["question"], row["gold"], row["generated"])

        large_v: bool | None = None
        if large_llm:
            time.sleep(2.1)  # Groq free tier: 30 RPM
            large_v = judge_correct(large_llm, q["question"], row["gold"], row["generated"])

        human_v = row["judge_correct"].upper() == "YES"

        rows_out.append(
            {
                "id": row["id"],
                "type": row["type"],
                "human_correct": row["judge_correct"],
                "small_correct": "YES" if small_v else "NO",
                "small_agree": human_v == small_v,
                "large_correct": ("YES" if large_v else "NO") if large_v is not None else "N/A",
                "large_agree": (human_v == large_v) if large_v is not None else "N/A",
            }
        )

    if not rows_out:
        print("No results.")
        return

    n = len(rows_out)
    small_pct = compute_agreement(
        [r["human_correct"] == "YES" for r in rows_out],
        [r["small_correct"] == "YES" for r in rows_out],
    )

    print(f"\n--- Judge calibration ({n} examples) ---")
    print(f"Small judge (Qwen2.5 3B):  {small_pct:.1%} agreement with human")

    if large_llm:
        large_pct = compute_agreement(
            [r["human_correct"] == "YES" for r in rows_out],
            [r["large_correct"] == "YES" for r in rows_out if r["large_correct"] != "N/A"],
        )
        print(f"Large judge (Groq 27B):    {large_pct:.1%} agreement with human")

    with open(COMPARISON_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows_out[0].keys())
        writer.writeheader()
        writer.writerows(rows_out)

    print(f"\nWritten to {COMPARISON_PATH}")


if __name__ == "__main__":
    main()
