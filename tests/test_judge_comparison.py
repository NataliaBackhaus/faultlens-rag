"""Tests for the judge calibration comparison logic."""

import json
from unittest.mock import MagicMock

from scripts.judge_comparison import (
    compute_agreement,
    judge_correct,
    load_handcheck,
    load_questions_by_id,
)

# --- compute_agreement ---


def test_compute_agreement_all_match():
    human = [True, True, False, True]
    judge = [True, True, False, True]
    assert compute_agreement(human, judge) == 1.0


def test_compute_agreement_none_match():
    human = [True, True, False]
    judge = [False, False, True]
    assert compute_agreement(human, judge) == 0.0


def test_compute_agreement_partial():
    human = [True, True, False, False]
    judge = [True, False, False, True]
    assert compute_agreement(human, judge) == 0.5


def test_compute_agreement_empty():
    assert compute_agreement([], []) == 0.0


def test_compute_agreement_all_negative():
    human = [False, False, False]
    judge = [False, False, False]
    assert compute_agreement(human, judge) == 1.0


# --- judge_correct ---


def _make_llm(response: str) -> MagicMock:
    llm = MagicMock()
    llm.generate.return_value = response
    return llm


def test_judge_correct_yes():
    llm = _make_llm("CORRECT: YES")
    assert (
        judge_correct(llm, "What is event 34?", "DC overvoltage", "DC overvoltage detected") is True
    )


def test_judge_correct_no():
    llm = _make_llm("CORRECT: NO")
    assert judge_correct(llm, "What is event 34?", "DC overvoltage", "Communication error") is False


def test_judge_correct_case_insensitive():
    llm = _make_llm("correct: yes")
    assert judge_correct(llm, "Q?", "Gold", "Generated") is True


def test_judge_correct_prompt_contains_question():
    llm = _make_llm("CORRECT: YES")
    judge_correct(llm, "What is event 7?", "Grid fault", "Frequency out of range")
    prompt = llm.generate.call_args[0][0]
    assert "What is event 7?" in prompt


def test_judge_correct_prompt_contains_gold():
    llm = _make_llm("CORRECT: YES")
    judge_correct(llm, "Q?", "PE connection missing", "Some answer")
    prompt = llm.generate.call_args[0][0]
    assert "PE connection missing" in prompt


def test_judge_correct_prompt_contains_generated():
    llm = _make_llm("CORRECT: NO")
    judge_correct(llm, "Q?", "Gold answer", "Generated answer text")
    prompt = llm.generate.call_args[0][0]
    assert "Generated answer text" in prompt


# --- load_handcheck and load_questions_by_id (file I/O tests) ---


def test_load_handcheck_reads_csv(tmp_path, monkeypatch):
    csv_content = "id,type,abstained,judge_faithful,judge_correct,gold,generated\n"
    csv_content += "q001,code_lookup,False,YES,YES,Gold answer,Generated answer\n"
    p = tmp_path / "judge_handcheck.csv"
    p.write_text(csv_content)

    monkeypatch.setattr("scripts.judge_comparison.HANDCHECK_PATH", p)
    rows = load_handcheck()
    assert len(rows) == 1
    assert rows[0]["id"] == "q001"
    assert rows[0]["judge_correct"] == "YES"


def test_load_questions_by_id(tmp_path, monkeypatch):
    q = {
        "id": "q001",
        "question": "Event 34?",
        "gold_answer": "DC overvoltage",
        "type": "code_lookup",
    }
    p = tmp_path / "questions.jsonl"
    p.write_text(json.dumps(q) + "\n")

    monkeypatch.setattr("scripts.judge_comparison.QUESTIONS_PATH", p)
    questions = load_questions_by_id()
    assert "q001" in questions
    assert questions["q001"]["question"] == "Event 34?"


def test_load_questions_by_id_skips_blank_lines(tmp_path, monkeypatch):
    q = {"id": "q001", "question": "Q?", "gold_answer": "A", "type": "code_lookup"}
    p = tmp_path / "questions.jsonl"
    p.write_text(json.dumps(q) + "\n\n")

    monkeypatch.setattr("scripts.judge_comparison.QUESTIONS_PATH", p)
    questions = load_questions_by_id()
    assert len(questions) == 1
