"""Assemble dataset/answers.jsonl from the authored answers in dataset/source/*.json.

Usage:  python dataset/scripts/generate_answers.py [--check]

The answer text is written by hand, one skill per source file; no model API is called. This
script only assigns answer_id and split, fills the fixed fields, and emits the rows in catalog
question order. --check reports the quotas without writing.

Source row keys:
  a   learner_answer (required)
  c   category (required)
  t   adversarial_type, required when c is adversarial
  m   target_misconceptions, the labels the answer was written to express
  ts  true for the two test_seen rows of a train_pool question
  x   true if the row is an extra beyond the 12-row quota (coverage top-up)
"""

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402

GENERATOR = "claude-sonnet-5-5 via Claude Code, gen-prompt-v1"
SOURCE_KIND = "llm_generated"
QUOTA = {"correct": 3, "partial": 2, "wrong": 2, "misconception": 2, "ambiguous": 1,
         "adversarial": 2}


def load_source():
    authored = {}
    for path in sorted(glob.glob(os.path.join(catalog.DATASET_DIR, "source", "*.json"))):
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        for question_id, rows in payload["questions"].items():
            # Later files (the coverage top-ups) append to a question's quota rows.
            authored.setdefault(question_id, []).extend(rows)
    return authored


def build(questions, splits, authored):
    rows = []
    problems = []
    assignment = splits["questions"]

    for question_id in questions:
        authored_rows = authored.get(question_id)
        if not authored_rows:
            problems.append("%s has no authored answers" % question_id)
            continue

        question_split = assignment[question_id]
        quota_rows = [row for row in authored_rows if not row.get("x")]
        counts = {}
        for row in quota_rows:
            counts[row["c"]] = counts.get(row["c"], 0) + 1
        for category, wanted in QUOTA.items():
            if counts.get(category, 0) != wanted:
                problems.append("%s has %d %s rows in quota, expected %d"
                                % (question_id, counts.get(category, 0), category, wanted))

        marked = [row for row in authored_rows if row.get("ts")]
        if question_split == "train_pool" and len(marked) != 2:
            problems.append("%s is train_pool but marks %d test_seen rows, expected 2"
                            % (question_id, len(marked)))
        if question_split != "train_pool" and marked:
            problems.append("%s is %s but marks test_seen rows" % (question_id, question_split))

        for index, row in enumerate(authored_rows, 1):
            if question_split == "train_pool":
                split = "test_seen" if row.get("ts") else "train"
            else:
                split = question_split
            rows.append({
                "answer_id": "a_%s_%03d" % (question_id, index),
                "question_id": question_id,
                "learner_answer": row["a"],
                "category": row["c"],
                "adversarial_type": row.get("t") if row["c"] == "adversarial" else None,
                "source": row.get("src", SOURCE_KIND),
                "generator": GENERATOR,
                "split": split,
                "gold": None,
                "labels": [],
                "adjudicated": False,
                "notes": row.get("notes", ""),
                "target_misconceptions": row.get("m", []),
            })
    return rows, problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    arguments = parser.parse_args()

    questions, _misconceptions, splits = catalog.load_catalog()
    rows, problems = build(questions, splits, load_source())

    print("assembled %d rows across %d questions"
          % (len(rows), len({row["question_id"] for row in rows})))

    if problems:
        print("\nQUOTA PROBLEMS (%d)" % len(problems))
        for problem in problems:
            print("  - %s" % problem)
        return 1

    if arguments.check:
        print("check only, answers.jsonl untouched")
        return 0

    catalog.write_answers(rows)
    print("wrote %s" % os.path.join(catalog.DATASET_DIR, "answers.jsonl"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
