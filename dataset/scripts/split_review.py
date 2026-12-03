"""Split the held-out review sheet between annotators, keeping the blind check valid.

Usage:  python dataset/scripts/split_review.py --people krish karishma yuvraj --blind yuvraj

Reads dataset/review_heldout.csv and dataset/review_double_blind.csv (made by prelabel.py) and writes:
  dataset/review_<person>.csv         that person's share of held-out rows (LLM pre-filled, correct them)
  dataset/review_blind_<person>.csv   the blind sheet, for the --blind person only (fill from scratch)

Every row on the blind sheet is reviewed in the held-out sheet by someone OTHER than the blind
annotator, so the two labels on it are independent. Work is balanced: the blind person gets
fewer held-out rows to make up for the blind sheet.

Import each file under its owner's name, e.g.
  python dataset/scripts/import_labels.py dataset/review_krish.csv krish
  python dataset/scripts/import_labels.py dataset/review_blind_yuvraj.csv yuvraj
then:  python dataset/scripts/agreement.py --second yuvraj
"""

import argparse
import csv
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402


def read(path):
    with open(path, "rb") as handle:
        raw = handle.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    rows = list(csv.reader(io.StringIO(text, newline="")))
    return rows[0], rows[1:]


def write(path, header, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    print("wrote %s (%d rows)" % (path, len(rows)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--people", nargs="+", required=True)
    parser.add_argument("--blind", required=True)
    arguments = parser.parse_args()
    people = [p.strip().lower() for p in arguments.people]
    blind = arguments.blind.strip().lower()
    if blind not in people or len(people) < 2:
        raise SystemExit("--blind must be one of --people, and at least two people are needed")

    header, held = read(os.path.join(catalog.DATASET_DIR, "review_heldout.csv"))
    blind_header, blind_rows = read(os.path.join(catalog.DATASET_DIR, "review_double_blind.csv"))
    blind_ids = {row[0] for row in blind_rows}
    missing = blind_ids - {row[0] for row in held}
    if missing:
        raise SystemExit("blind sheet has rows not in review_heldout.csv; re-run prelabel.py first")

    others = [p for p in people if p != blind]
    load = {p: 0 for p in people}
    load[blind] = len(blind_rows)
    share = {p: [] for p in people}
    # blind rows first, only to the other people
    for row in held:
        if row[0] in blind_ids:
            person = min(others, key=lambda p: (load[p], others.index(p)))
            share[person].append(row)
            load[person] += 1
    for row in held:
        if row[0] not in blind_ids:
            person = min(people, key=lambda p: (load[p], people.index(p)))
            share[person].append(row)
            load[person] += 1

    for person in people:
        write(os.path.join(catalog.DATASET_DIR, "review_%s.csv" % person), header, share[person])
    write(os.path.join(catalog.DATASET_DIR, "review_blind_%s.csv" % blind), blind_header, blind_rows)
    print("total work per person (held-out + blind):",
          ", ".join("%s %d" % (p, load[p]) for p in people))
    return 0


if __name__ == "__main__":
    sys.exit(main())
