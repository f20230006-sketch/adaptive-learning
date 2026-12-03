"""Replace generated answer text with hand-written text from a filled humanize_sheet.csv.

Usage:  python dataset/scripts/import_humanized.py <filled_sheet.csv> [--dry-run]

For every row with a non-empty new_answer, learner_answer is replaced and source becomes
"human_edited". Nothing else changes: the id, question, category, adversarial_type, split,
target_misconceptions, gold and labels are all left as they were, so the row keeps its place in
the splits and its coverage contribution. Rows with new_answer left blank are skipped.

Run validate_dataset.py afterwards; rewriting text can create a near-duplicate.
"""

import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402

NEW_SOURCE = "human_edited"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sheet")
    parser.add_argument("--dry-run", action="store_true")
    arguments = parser.parse_args()

    rows = []
    for _number, row, _raw in catalog.read_answers():
        if row is None:
            print("answers.jsonl has a malformed line; run validate_dataset.py first")
            return 1
        rows.append(row)
    by_id = {row["answer_id"]: row for row in rows}

    errors = []
    applied = 0
    skipped = 0
    unchanged = 0

    with open(arguments.sheet, "r", encoding="utf-8", newline="") as handle:
        for line_number, record in enumerate(csv.DictReader(handle), 2):
            answer_id = (record.get("answer_id") or "").strip()
            where = "%s line %d" % (os.path.basename(arguments.sheet), line_number)
            row = by_id.get(answer_id)
            if row is None:
                errors.append("%s: unknown answer_id %r" % (where, answer_id))
                continue

            replacement = record.get("new_answer")
            if replacement is None or not replacement.strip():
                skipped += 1
                continue
            replacement = replacement.strip()

            if not 1 <= len(replacement) <= 4000:
                errors.append("%s: new_answer is %d characters, outside 1 to 4000"
                              % (where, len(replacement)))
                continue
            if replacement == row["learner_answer"]:
                unchanged += 1
                continue

            row["learner_answer"] = replacement
            row["source"] = NEW_SOURCE
            applied += 1

    if errors:
        print("ERRORS (%d), nothing written" % len(errors))
        for error in errors:
            print("  - %s" % error)
        return 1

    human = sum(1 for row in rows if row["source"] in ("human_written", NEW_SOURCE))
    print("%d rows rewritten as %s" % (applied, NEW_SOURCE))
    print("  %d sheet rows blank, %d identical to the original" % (skipped, unchanged))
    print("  human share would be %d of %d (%.1f%%, guide target %.0f%%)"
          % (human, len(rows), 100.0 * human / (len(rows) or 1),
             100 * catalog.HUMAN_SHARE_TARGET))

    if arguments.dry_run:
        print("dry run, answers.jsonl untouched")
        return 0

    catalog.write_answers(rows)
    print("updated %s" % os.path.join(catalog.DATASET_DIR, "answers.jsonl"))
    print("now re-run validate_dataset.py; new text can collide with an existing row")
    return 0


if __name__ == "__main__":
    sys.exit(main())
