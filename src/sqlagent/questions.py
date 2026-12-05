"""Load the evaluation questions and their gold results."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .config import PROJECT_ROOT

EVAL_DIR = PROJECT_ROOT / "eval"


@dataclass(frozen=True)
class Question:
    id: str
    type: str  # clear | ambiguous | unanswerable
    question: str
    split: str
    raw: dict = field(repr=False, compare=False)

    @property
    def expected_action(self) -> str:
        return self.raw.get("expected_action", "answer")

    @property
    def ordered(self) -> bool:
        return bool(self.raw.get("ordered", False))

    def gold(self) -> dict | None:
        """{'columns': [...], 'rows': [[...]], 'ordered': bool} for clear questions, else None."""
        if self.type != "clear":
            return None
        return json.loads((EVAL_DIR / "gold" / f"{self.id}.json").read_text(encoding="utf-8"))


def load_questions(split: str, path: Path | None = None) -> list[Question]:
    """split: 'dev' or 'holdout'."""
    if split not in ("dev", "holdout"):
        raise ValueError(f"unknown split {split!r}")
    path = path or EVAL_DIR / f"{split}.yaml"
    items = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [Question(q["id"], q["type"], q["question"], q["split"], q) for q in items]
