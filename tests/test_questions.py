"""Structure of the question set: 60 questions, 40 dev / 20 held-out, required fields per type."""

import json
from collections import Counter
from pathlib import Path

import pytest

from sqlagent.questions import load_questions

EVAL = Path(__file__).resolve().parents[1] / "eval"
REQUIRED = {
    "clear": {"difficulty", "ordered", "traps", "gold_sql"},
    "ambiguous": {"unclear", "interpretations", "expected_clarification", "expected_action"},
    "unanswerable": {"missing_data", "expected_action"},
}


@pytest.fixture(scope="module")
def dev():
    return load_questions("dev")


@pytest.fixture(scope="module")
def holdout():
    return load_questions("holdout")


def test_counts(dev, holdout):
    assert len(dev) == 40 and len(holdout) == 20
    assert Counter(q.type for q in dev + holdout) == {"clear": 36, "ambiguous": 12, "unanswerable": 12}
    assert Counter(q.type for q in holdout) == {"clear": 12, "ambiguous": 4, "unanswerable": 4}


def test_ids_unique_and_disjoint(dev, holdout):
    ids = [q.id for q in dev + holdout]
    assert len(ids) == len(set(ids))


def test_split_field_matches_file(dev, holdout):
    assert all(q.split == "dev" for q in dev)
    assert all(q.split == "holdout" for q in holdout)


def test_required_fields(dev, holdout):
    for q in dev + holdout:
        missing = REQUIRED[q.type] - {k for k, v in q.raw.items() if v is not None}
        assert not missing, f"{q.id} missing {missing}"


def test_expected_actions(dev, holdout):
    for q in dev + holdout:
        assert q.expected_action == {"clear": "answer", "ambiguous": "ask", "unanswerable": "refuse"}[q.type]


def test_every_clear_question_has_gold_result(dev, holdout):
    for q in dev + holdout:
        if q.type == "clear":
            gold = json.loads((EVAL / "gold" / f"{q.id}.json").read_text())
            assert gold["rows"], q.id
