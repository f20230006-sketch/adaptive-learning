"""Inputs and validation for the separately versioned Gemini annotation sidecar."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import catalog
from import_labels import rubric_score

DATASET = HERE.parent / "answers.jsonl"
CORPUS_HASH = "6f30aa497cb6c4cb2ab3d43b9a5cd38814b98194536484219b0cb46cfa5e8c73"
FREE_MODELS = ("gemini-3.8-flash", "gemini-3.5-flash-lite")
PROMPTS = {
    "first": (HERE / "annotator-v1.txt").read_text(encoding="utf-8"),
    "second": (HERE / "reviewer-v1.txt").read_text(encoding="utf-8") + "\n" +
              (HERE / "annotator-v1.txt").read_text(encoding="utf-8"),
}
SCHEMA = json.loads((HERE / "annotation-schema.json").read_text(encoding="utf-8"))
PRIVATE_TEXT = re.compile(
    r"https?://|www\.|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|\b(?:\d[- ().]?){9,}\b|"
    r"\b(?:api[_ -]?key|password|passport number|credit card number|social security number)\s*[:=]",
    re.I,
)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def corpus():
    if digest(DATASET) != CORPUS_HASH:
        raise ValueError("Outbound annotations require the exact documented candidate corpus")
    rows = [row for _, row, _ in catalog.read_answers(DATASET)]
    if not all(rows) or len({row["answer_id"] for row in rows}) != len(rows):
        raise ValueError("Invalid candidate inventory")
    return {row["answer_id"]: row for row in rows}


def calibration(rows, seed=20261203):
    """Three per draft stratum where available. Draft labels guide sampling only."""
    rng = random.Random(seed)
    selected = []
    for category in catalog.CATEGORIES:
        group = sorted(row["answer_id"] for row in rows.values()
                       if row["split"] == "dev" and row["source"] == "llm_generated"
                       and row["category"] == category and eligible(row))
        rng.shuffle(group)
        selected.extend(group[:3])
    rng.shuffle(selected)
    return selected


def eligible(row):
    return (row["split"] in {"train", "dev"} and row["source"] == "llm_generated"
            and not PRIVATE_TEXT.search(row["learner_answer"]))


def payload(row, questions, misconceptions):
    if not eligible(row):
        raise ValueError("Outbound records must be synthetic train/dev and pass the local text filter")
    question = questions[row["question_id"]]
    return {
        "answer_id": row["answer_id"], "question_id": row["question_id"],
        "question": question["question"], "candidate_answer": row["learner_answer"],
        "concepts": [{"id": f"c{i}", "text": concept}
                     for i, concept in enumerate(question["expected_concepts"], 1)],
        "allowed_misconceptions": [{"id": m["id"], "description": m["description"]}
                                   for m in catalog.allowed_misconceptions(question, misconceptions)],
    }


def validate_shape(value, rule, field="annotation"):
    kind = rule["type"]
    if kind == "object" and isinstance(value, dict):
        fields = rule["properties"]
        if set(value) != set(fields):
            raise ValueError(f"{field}: missing or extra fields")
        for name, nested in fields.items():
            validate_shape(value[name], nested, f"{field}.{name}")
    elif kind == "array" and isinstance(value, list) and len(value) <= 24:
        for item in value:
            validate_shape(item, rule["items"], field + "[]")
    elif kind == "string" and isinstance(value, str) and len(value) <= 1500:
        if "enum" in rule and value not in rule["enum"]:
            raise ValueError(f"{field}: invalid choice")
    elif kind == "boolean" and type(value) is bool:
        return
    else:
        raise ValueError(f"{field}: invalid type or size")


def validated(value, item):
    validate_shape(value, SCHEMA)
    if any(value[k] != item[k] for k in ("answer_id", "question_id")):
        raise ValueError("Answer or question ID mismatch")
    expected = [c["id"] for c in item["concepts"]]
    if [c["id"] for c in value["concepts"]] != expected:
        raise ValueError("Concept IDs must match the rubric in order exactly once")
    allowed = {m["id"] for m in item["allowed_misconceptions"]}
    labels = [m["id"] for m in value["misconceptions"]]
    if len(labels) != len(set(labels)) or not set(labels) <= allowed:
        raise ValueError("Duplicate or out-of-rubric misconception")
    spans = [c["quote"] for c in value["concepts"] if c["judgment"] != "not_met"]
    if any(c["quote"] for c in value["concepts"] if c["judgment"] == "not_met"):
        raise ValueError("Missing concept must not have a positive quote")
    spans.extend(m["quote"] for m in value["misconceptions"])
    spans.extend(e["quote"] for e in value["factual_errors"])
    if any(not span.strip() or span not in item["candidate_answer"] for span in spans):
        raise ValueError("Evidence must be a nonempty exact learner span")
    if any(not e["explanation"].strip() for e in value["factual_errors"]) or not value["justification"].strip():
        raise ValueError("Factual explanations and justification must be nonempty")
    if value["ambiguity_flags"] and not value["human_review"]:
        raise ValueError("Ambiguity must be referred for review")
    cap = "core misconception" if labels else "other incorrect claim" if value["factual_errors"] else "none"
    score = rubric_score([c["judgment"] for c in value["concepts"]], cap)
    return {**value, "correctness": score, "cap": cap}


def strict_json(text):
    def pairs(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("Duplicate JSON field")
        return result

    return json.loads(text, object_pairs_hook=pairs)


def tally(values):
    return dict(Counter(values))
