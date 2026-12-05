"""Produce reproducible dataset composition and textual overlap evidence."""
import argparse
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from hashlib import sha256
import itertools
import json
from pathlib import Path
import re

import catalog


def normalize(answer):
    return " ".join(re.findall(r"\w+", answer.casefold()))


def audit(path):
    rows = [row for _, row, _ in catalog.read_answers(path)]
    questions, misconceptions, splits = catalog.load_catalog()
    by_text = defaultdict(list)
    by_question = defaultdict(list)
    by_split = defaultdict(set)
    for row in rows:
        text = normalize(row["learner_answer"])
        by_text[text].append(row)
        by_question[row["question_id"]].append((row, text))
        by_split[row["split"]].add(row["question_id"])
    duplicates = [[r["answer_id"] for r in group]
                  for text, group in by_text.items() if text and len(group) > 1]
    cross_split_exact = [[r["answer_id"] for r in group]
                         for text, group in by_text.items()
                         if text and len({r["split"] for r in group}) > 1]
    near_train_heldout = []
    for group in by_question.values():
        fitting = [(r, text) for r, text in group if r["split"] == "train"]
        heldout = [(r, text) for r, text in group if r["split"].startswith("test")]
        for (train, a), (test, b) in itertools.product(fitting, heldout):
            ratio = SequenceMatcher(None, a, b, autojunk=False).ratio()
            if ratio >= .6:
                near_train_heldout.append([train["answer_id"], test["answer_id"], round(ratio, 4)])
    return {
        "version": "candidate dataset-v1", "rubrics": splits["rubrics_version"],
        "answer_sha256": sha256(path.read_bytes()).hexdigest(),
        "rows": len(rows), "unique_ids": len({r["answer_id"] for r in rows}),
        "catalog_questions": len(questions), "catalog_misconceptions": len(misconceptions),
        "skills_covered": Counter(questions[r["question_id"]]["skill"] for r in rows),
        "source": Counter(r["source"] for r in rows),
        "split": Counter(r["split"] for r in rows),
        "category": Counter(r["category"] for r in rows),
        "questions_by_split": {key: sorted(value) for key, value in by_split.items()},
        "adversarial_type": Counter(r["adversarial_type"] for r in rows if r["adversarial_type"]),
        "target_label_coverage": Counter(label for r in rows for label in r["target_misconceptions"]),
        "gold_label_coverage": Counter(label for r in rows if r["gold"] for label in r["gold"]["misconceptions"]),
        "annotated_rows": sum(bool(r["labels"]) for r in rows),
        "double_annotated_rows": sum(len(r["labels"]) >= 2 for r in rows),
        "gold_rows": sum(r["gold"] is not None for r in rows),
        "normalized_exact_duplicates": duplicates,
        "normalized_cross_split_exact_duplicates": cross_split_exact,
        "normalized_same_question_train_test_similarity_at_least_0_6": near_train_heldout,
        "unseen_question_overlap_with_train": sorted(by_split["test_unseen"] & by_split["train"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--answers", type=Path, default=Path(catalog.DATASET_DIR) / "answers.jsonl")
    args = parser.parse_args()
    args.out.write_text(json.dumps(audit(args.answers), indent=2, sort_keys=True) + "\n", encoding="utf-8")
