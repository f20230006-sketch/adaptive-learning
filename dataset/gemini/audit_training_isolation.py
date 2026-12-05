"""Measure overlap in the frozen research split without relabelling a single record."""
import argparse
from collections import defaultdict
from pathlib import Path

from annotation import CORPUS_HASH, corpus
from annotate_gemini import write_json
from local_training_question_pilot import HERE, pilot_cases


def audit():
    rows = corpus()
    by_split = defaultdict(list)
    for row in rows.values():
        by_split[row["split"]].append(row)
    questions = {split: {row["question_id"] for row in group} for split, group in by_split.items()}
    all_test = questions["test_seen"] | questions["test_unseen"]
    cases = list(pilot_cases(HERE / "new_question_pilot.json"))
    return {
        "frozen_corpus_sha256": CORPUS_HASH,
        "answer_count_by_split": {name: len(group) for name, group in by_split.items()},
        "unique_question_count_by_split": {name: len(group) for name, group in questions.items()},
        "exact_train_seen_question_intersection": sorted(questions["train"] & questions["test_seen"]),
        "exact_train_unseen_question_intersection": sorted(questions["train"] & questions["test_unseen"]),
        "strict_train_question_ids": sorted(questions["train"] - all_test),
        "strict_train_answer_count": sum(r["question_id"] not in all_test for r in by_split["train"]),
        "unique_answers_by_id": len(rows),
        "new_train_only_question_ids": sorted({r["question_id"] for r in cases}),
        "new_train_only_answers": len(cases),
        "new_train_only_human_validated_targets": 0,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    write_json(p.parse_args().output, audit())
