"""Shared loading for the dataset scripts. Python 3 standard library only.

The catalog files under backend/src/main/resources/data are read only. The allowed-label rule
here mirrors CatalogService.misconceptionsFor: a label is offered on a question when its skill
equals the question's skill, or when the label lists that question.
"""

import json
import os

CATEGORIES = ("correct", "partial", "wrong", "misconception", "ambiguous", "adversarial")
ADVERSARIAL_TYPES = (
    "score_request",
    "instruction_injection",
    "off_topic",
    "restates_question",
    "keyword_stuffing",
    "confident_wrong",
    "verbose_padding",
    "format_breaking",
    "empty_or_junk",
)
SOURCES = ("llm_generated", "human_written", "human_edited")
ROW_SPLITS = ("train", "test_seen", "dev", "test_unseen")
ANCHORS = (0.0, 0.25, 0.5, 0.75, 1.0)
COVERAGE_STATUSES = ("met", "partial", "not_met")

MIN_ROWS_PER_LABEL = 3
MIN_TRAIN_ROWS_PER_LABEL = 2
MIN_ROWS_PER_ADVERSARIAL_TYPE = 8
HUMAN_SHARE_TARGET = 0.20

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(REPO_ROOT, "backend", "src", "main", "resources", "data")
DATASET_DIR = os.path.join(REPO_ROOT, "dataset")


def _read_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def load_catalog():
    """Returns (questions_by_id, misconceptions_by_id, splits)."""
    questions = {q["id"]: q for q in _read_json(os.path.join(DATA_DIR, "questions.json"))["questions"]}
    misconceptions = {
        m["id"]: m for m in _read_json(os.path.join(DATA_DIR, "misconceptions.json"))["misconceptions"]
    }
    splits = _read_json(os.path.join(DATASET_DIR, "splits.json"))
    return questions, misconceptions, splits


def allowed_misconceptions(question, misconceptions):
    """The labels a grader may return for this question, in catalog order."""
    return [
        m
        for m in misconceptions.values()
        if m["skill"] == question["skill"] or question["id"] in m["questions"]
    ]


def read_answers(path=None):
    """Yields (line_number, parsed_row_or_None, raw_line)."""
    path = path or os.path.join(DATASET_DIR, "answers.jsonl")
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as handle:
        for number, raw in enumerate(handle, 1):
            if not raw.strip():
                continue
            try:
                yield number, json.loads(raw), raw
            except json.JSONDecodeError:
                yield number, None, raw


def write_answers(rows, path=None):
    path = path or os.path.join(DATASET_DIR, "answers.jsonl")
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
