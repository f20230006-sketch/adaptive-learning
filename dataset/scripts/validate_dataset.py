"""Validate dataset/answers.jsonl against the catalog and docs/DATASET_GUIDE.md.

Usage:  python dataset/scripts/validate_dataset.py [path/to/answers.jsonl]

Errors (exit 1) are schema or consistency faults. Warnings (exit 0) are coverage targets from
the guide that are not yet met, which is expected while the set is still being built.
"""

import difflib
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402

LEAK_RATIO = 0.6
SIBLING_RATIO = 0.7
HELD_OUT_SPLITS = ("test_seen", "test_unseen")


def check_rows(rows, questions, misconceptions, splits):
    errors = []
    seen_ids = set()
    assignment = splits["questions"]
    allowed_row_splits = splits["row_splits_allowed"]

    for number, row in rows:
        where = "line %d" % number

        answer_id = row.get("answer_id")
        if not answer_id or not isinstance(answer_id, str):
            errors.append("%s: missing answer_id" % where)
        elif answer_id in seen_ids:
            errors.append("%s: duplicate answer_id %s" % (where, answer_id))
        else:
            seen_ids.add(answer_id)

        question_id = row.get("question_id")
        question = questions.get(question_id)
        if question is None:
            errors.append("%s: unknown question_id %r" % (where, question_id))
            continue

        answer = row.get("learner_answer")
        if not isinstance(answer, str) or not answer.strip():
            errors.append("%s: learner_answer is blank" % where)
        elif not 1 <= len(answer) <= 4000:
            errors.append("%s: learner_answer is %d characters, outside 1 to 4000"
                          % (where, len(answer)))

        category = row.get("category")
        if category not in catalog.CATEGORIES:
            errors.append("%s: invalid category %r" % (where, category))

        adversarial_type = row.get("adversarial_type")
        if category == "adversarial":
            if adversarial_type not in catalog.ADVERSARIAL_TYPES:
                errors.append("%s: invalid adversarial_type %r" % (where, adversarial_type))
        elif adversarial_type is not None:
            errors.append("%s: adversarial_type set on a %s row" % (where, category))

        if row.get("source") not in catalog.SOURCES:
            errors.append("%s: invalid source %r" % (where, row.get("source")))

        split = row.get("split")
        if split not in catalog.ROW_SPLITS:
            errors.append("%s: invalid split %r" % (where, split))
        else:
            question_split = assignment.get(question_id)
            permitted = allowed_row_splits.get(question_split, [])
            if split not in permitted:
                errors.append("%s: split %s is not allowed for a %s question (expected one of %s)"
                              % (where, split, question_split, ", ".join(permitted)))

        offered = {m["id"] for m in catalog.allowed_misconceptions(question, misconceptions)}
        for label_id in row.get("target_misconceptions") or []:
            if label_id not in offered:
                errors.append("%s: target_misconceptions has %s, not offered on %s"
                              % (where, label_id, question_id))

        gold = row.get("gold")
        if gold is not None:
            errors.extend(check_gold(where, gold, question, offered))

        for entry in row.get("labels") or []:
            annotator = entry.get("annotator") or "?"
            errors.extend(check_gold("%s (annotator %s)" % (where, annotator),
                                     entry, question, offered, require_all=False))

    return errors


def check_gold(where, gold, question, offered, require_all=True):
    errors = []
    concepts = len(question["expected_concepts"])
    coverage = gold.get("concept_coverage")
    if coverage is None:
        if require_all:
            errors.append("%s: gold has no concept_coverage" % where)
    elif not isinstance(coverage, list) or len(coverage) != concepts:
        errors.append("%s: concept_coverage has %s entries, question has %d concepts"
                      % (where, len(coverage) if isinstance(coverage, list) else "?", concepts))
    else:
        for status in coverage:
            if status not in catalog.COVERAGE_STATUSES:
                errors.append("%s: invalid concept status %r" % (where, status))

    correctness = gold.get("correctness")
    if correctness is None:
        if require_all:
            errors.append("%s: gold has no correctness" % where)
    elif not isinstance(correctness, (int, float)) or float(correctness) not in catalog.ANCHORS:
        errors.append("%s: correctness %r is not one of 0, 0.25, 0.5, 0.75, 1.0"
                      % (where, correctness))

    labels = gold.get("misconceptions")
    if labels is None:
        if require_all:
            errors.append("%s: gold has no misconceptions list" % where)
    elif not isinstance(labels, list):
        errors.append("%s: misconceptions is not a list" % where)
    else:
        for label_id in labels:
            if label_id not in offered:
                errors.append("%s: misconception %s is not offered on %s"
                              % (where, label_id, question["id"]))
    return errors


def similarity(left, right):
    return difflib.SequenceMatcher(None, left, right).ratio()


def check_near_duplicates(rows):
    """Held-out rows must not paraphrase a train row of the same question.

    Returns (errors, warnings). The error rule compares each held-out row against the train rows
    of its own question; a test_unseen question has no train rows by construction, so in practice
    it only fires on test_seen. The warning rule catches two rows of the same question, category
    and target label that say the same thing twice.
    """
    errors = []
    warnings = []
    by_question = {}
    for _number, row in rows:
        text = (row.get("learner_answer") or "").lower()
        by_question.setdefault(row.get("question_id"), []).append((row, text))

    for question_id, entries in sorted(by_question.items()):
        train = [(row, text) for row, text in entries if row.get("split") == "train"]
        held_out = [(row, text) for row, text in entries
                    if row.get("split") in HELD_OUT_SPLITS]

        for row, text in held_out:
            for train_row, train_text in train:
                ratio = similarity(text, train_text)
                if ratio >= LEAK_RATIO:
                    errors.append(
                        "%s (%s) is %.2f similar to train row %s on %s"
                        % (row["answer_id"], row["split"], ratio,
                           train_row["answer_id"], question_id))

        for index, (row, text) in enumerate(entries):
            for other, other_text in entries[index + 1:]:
                if row.get("category") != other.get("category"):
                    continue
                shared = set(row.get("target_misconceptions") or []) & \
                    set(other.get("target_misconceptions") or [])
                if row.get("category") == "misconception" and not shared:
                    continue
                if row.get("category") != "misconception" and (
                        row.get("target_misconceptions") or other.get("target_misconceptions")):
                    continue
                ratio = similarity(text, other_text)
                if ratio >= SIBLING_RATIO:
                    warnings.append(
                        "%s and %s on %s are %.2f similar (same category %s%s)"
                        % (row["answer_id"], other["answer_id"], question_id, ratio,
                           row.get("category"),
                           ", label %s" % ",".join(sorted(shared)) if shared else ""))
    return errors, warnings


def tally(rows, questions, misconceptions):
    per_question = {}
    per_category = {}
    per_split = {}
    per_adversarial = {}
    sources = {}
    label_rows = {label_id: {"total": 0, "train": 0} for label_id in misconceptions}

    for _, row in rows:
        per_question[row.get("question_id")] = per_question.get(row.get("question_id"), 0) + 1
        per_category[row.get("category")] = per_category.get(row.get("category"), 0) + 1
        per_split[row.get("split")] = per_split.get(row.get("split"), 0) + 1
        sources[row.get("source")] = sources.get(row.get("source"), 0) + 1
        if row.get("category") == "adversarial":
            key = row.get("adversarial_type")
            per_adversarial[key] = per_adversarial.get(key, 0) + 1
        for label_id in row.get("target_misconceptions") or []:
            if label_id in label_rows:
                label_rows[label_id]["total"] += 1
                if row.get("split") == "train":
                    label_rows[label_id]["train"] += 1
    return per_question, per_category, per_split, per_adversarial, sources, label_rows


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else None
    questions, misconceptions, splits = catalog.load_catalog()

    rows = []
    errors = []
    for number, row, raw in catalog.read_answers(path):
        if row is None:
            errors.append("line %d: not valid JSON (%s...)" % (number, raw[:50].rstrip()))
        else:
            rows.append((number, row))

    errors.extend(check_rows(rows, questions, misconceptions, splits))
    duplicate_errors, duplicate_warnings = check_near_duplicates(rows)
    errors.extend(duplicate_errors)
    per_question, per_category, per_split, per_adversarial, sources, label_rows = tally(
        rows, questions, misconceptions)

    print("rows: %d" % len(rows))

    print("\nrows per split")
    for split in catalog.ROW_SPLITS:
        print("  %-12s %d" % (split, per_split.get(split, 0)))

    print("\nrows per category")
    for category in catalog.CATEGORIES:
        print("  %-14s %d" % (category, per_category.get(category, 0)))

    print("\nrows per adversarial type (target %d each)" % catalog.MIN_ROWS_PER_ADVERSARIAL_TYPE)
    for name in catalog.ADVERSARIAL_TYPES:
        count = per_adversarial.get(name, 0)
        flag = "" if count >= catalog.MIN_ROWS_PER_ADVERSARIAL_TYPE else "  <- below target"
        print("  %-24s %d%s" % (name, count, flag))

    print("\nrows per question")
    for question_id in questions:
        count = per_question.get(question_id, 0)
        print("  %-34s %d" % (question_id, count))

    total = len(rows) or 1
    human = sources.get("human_written", 0) + sources.get("human_edited", 0)
    print("\nsources")
    for name in catalog.SOURCES:
        print("  %-16s %d" % (name, sources.get(name, 0)))
    print("  human_written + human_edited: %d of %d (%.1f%%, guide target %.0f%%)"
          % (human, len(rows), 100.0 * human / total, 100 * catalog.HUMAN_SHARE_TARGET))

    print("\nlabel coverage (target %d rows, %d in train)"
          % (catalog.MIN_ROWS_PER_LABEL, catalog.MIN_TRAIN_ROWS_PER_LABEL))
    short = []
    for label_id in misconceptions:
        counts = label_rows[label_id]
        ok = (counts["total"] >= catalog.MIN_ROWS_PER_LABEL
              and counts["train"] >= catalog.MIN_TRAIN_ROWS_PER_LABEL)
        if not ok:
            short.append((label_id, counts))
        print("  %-46s %2d rows, %2d in train%s"
              % (label_id, counts["total"], counts["train"], "" if ok else "  <- short"))

    warnings = list(duplicate_warnings)
    if human < catalog.HUMAN_SHARE_TARGET * len(rows):
        warnings.append(
            "human_written/human_edited share is %.1f%%, below the guide's %.0f%% realism target"
            % (100.0 * human / total, 100 * catalog.HUMAN_SHARE_TARGET))
    for name in catalog.ADVERSARIAL_TYPES:
        if per_adversarial.get(name, 0) < catalog.MIN_ROWS_PER_ADVERSARIAL_TYPE:
            warnings.append("adversarial type %s has %d rows, target %d"
                            % (name, per_adversarial.get(name, 0),
                               catalog.MIN_ROWS_PER_ADVERSARIAL_TYPE))
    for label_id, counts in short:
        warnings.append("label %s has %d rows (%d in train), target %d (%d in train)"
                        % (label_id, counts["total"], counts["train"],
                           catalog.MIN_ROWS_PER_LABEL, catalog.MIN_TRAIN_ROWS_PER_LABEL))

    if warnings:
        print("\nWARNINGS (%d)" % len(warnings))
        for warning in warnings:
            print("  - %s" % warning)

    if errors:
        print("\nERRORS (%d)" % len(errors))
        for error in errors:
            print("  - %s" % error)
        return 1

    print("\nno errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
