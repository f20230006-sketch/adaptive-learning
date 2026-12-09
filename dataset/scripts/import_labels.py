"""Merge a filled labelling_sheet.csv into answers.jsonl as one annotator's labels.

Usage:  python dataset/scripts/import_labels.py <filled_sheet.csv> <annotator> [--dry-run]

Writes into each row's "labels" list only. It never sets or changes "gold", which is produced by
adjudication (docs/DATASET_GUIDE.md section 6 step 6). Re-running for the same annotator replaces
that annotator's entry rather than adding a duplicate.
"""

import argparse
import csv
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402


def parse_correctness(raw, where, errors):
    text = (raw or "").strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        errors.append("%s: correctness %r is not a number" % (where, raw))
        return None
    if value not in catalog.ANCHORS:
        errors.append("%s: correctness %s is not one of 0, 0.25, 0.5, 0.75, 1.0" % (where, text))
        return None
    return value


def parse_misconceptions(raw, offered, where, errors):
    text = (raw or "").strip()
    if not text:
        return []
    parts = [part.strip() for part in text.replace("\n", ",").replace(";", ",").split(",")]
    labels = []
    for part in parts:
        if not part:
            continue
        label_id = part.split(":")[0].strip()
        if label_id not in offered:
            errors.append("%s: misconception %s is not offered on this question" % (where, label_id))
            continue
        if label_id not in labels:
            labels.append(label_id)
    return labels


def rubric_score(coverage, cap):
    points = 2 * coverage.count("met") + coverage.count("partial")
    size = len(coverage)
    rounded = ((4 * points + size - 1) // (2 * size)) / 4
    return min(rounded, {"none": 1, "core misconception": .5, "other incorrect claim": .75}[cap])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sheet")
    parser.add_argument("annotator")
    parser.add_argument("--dry-run", action="store_true")
    arguments = parser.parse_args()

    questions, misconceptions, _ = catalog.load_catalog()
    rows = []
    for _number, row, _raw in catalog.read_answers():
        if row is None:
            print("answers.jsonl has a malformed line; run validate_dataset.py first")
            return 1
        rows.append(row)
    # The 20 length-probe answers (split test_probe) live in their own file; their labels go back there.
    probe_path = os.path.join(catalog.DATASET_DIR, "team_v1", "length-probe-v1.jsonl")
    probe_rows = [row for _number, row, _raw in catalog.read_answers(probe_path) if row is not None]
    by_id = {row["answer_id"]: row for row in rows + probe_rows}

    errors = []
    applied = 0
    skipped = 0
    seen = set()

    # Sheets are written as utf-8-sig for Excel; Excel on Windows may save them back as cp1252.
    with open(arguments.sheet, "rb") as handle:
        raw = handle.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    if True:
        for line_number, record in enumerate(csv.DictReader(io.StringIO(text, newline="")), 2):
            answer_id = (record.get("answer_id") or "").strip()
            where = "%s line %d" % (os.path.basename(arguments.sheet), line_number)
            if answer_id in seen:
                errors.append("%s: duplicate answer_id %r" % (where, answer_id))
                continue
            seen.add(answer_id)
            row = by_id.get(answer_id)
            if row is None:
                errors.append("%s: unknown answer_id %r" % (where, answer_id))
                continue

            question = questions[row["question_id"]]
            concepts = len(question["expected_concepts"])
            offered = {m["id"] for m in catalog.allowed_misconceptions(question, misconceptions)}

            coverage = []
            blank = True
            for index in range(1, concepts + 1):
                status = (record.get("concept_%d_status" % index) or "").strip().lower()
                if status:
                    blank = False
                coverage.append(status)

            correctness = parse_correctness(record.get("correctness"), where, errors)
            if blank and correctness is None:
                skipped += 1
                continue

            for status in coverage:
                if status not in catalog.COVERAGE_STATUSES:
                    errors.append("%s: concept status %r must be met, partial or not_met"
                                  % (where, status))
            if correctness is None:
                errors.append("%s: correctness is required once any concept is filled in" % where)

            labels = parse_misconceptions(record.get("misconceptions"), offered, where, errors)
            evidence = (record.get("evidence") or "").strip()
            cap = (record.get("cap") or "").strip()
            if "evidence" in record and not evidence:
                errors.append("%s: evidence is required" % where)
            if "cap" in record:
                if cap not in {"none", "core misconception", "other incorrect claim"}:
                    errors.append("%s: unknown correctness cap" % where)
                elif correctness != rubric_score(coverage, cap) or (labels and cap != "core misconception"):
                    errors.append("%s: score, concept statuses and cap disagree" % where)
            entry = {
                "annotator": arguments.annotator,
                "concept_coverage": coverage,
                "correctness": correctness,
                "misconceptions": labels,
                "notes": (record.get("notes") or "").strip(),
            }
            if evidence:
                entry["evidence"] = evidence
            if cap:
                entry["cap"] = cap
            existing = [item for item in row.get("labels", [])
                        if item.get("annotator") == arguments.annotator]
            row["labels"] = [item for item in row.get("labels", [])
                             if item.get("annotator") != arguments.annotator]
            row["labels"].append(entry)
            applied += 1
            if existing:
                print("  replaced existing %s label on %s" % (arguments.annotator, answer_id))

    if errors:
        print("ERRORS (%d), nothing written" % len(errors))
        for error in errors:
            print("  - %s" % error)
        return 1

    print("%d rows labelled by %s, %d sheet rows left blank" % (applied, arguments.annotator, skipped))
    if arguments.dry_run:
        print("dry run, answers.jsonl untouched")
        return 0

    catalog.write_answers(rows)
    print("updated %s" % os.path.join(catalog.DATASET_DIR, "answers.jsonl"))
    if any(row.get("labels") for row in probe_rows):
        catalog.write_answers(probe_rows, probe_path)
        print("updated %s" % probe_path)
    print("gold was not touched; adjudicate separately")
    return 0


if __name__ == "__main__":
    sys.exit(main())
