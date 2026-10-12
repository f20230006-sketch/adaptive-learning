"""Export dataset/labelling_sheet.csv for annotators (docs/DATASET_GUIDE.md section 6 step 1).

Usage:  python dataset/scripts/export_labelling_sheet.py [--seed 20251011] [--out PATH]

Rows are grouped by question and shuffled within each question with a fixed seed, so the sheet
is reproducible. The columns category, adversarial_type, source and generator are hidden, as is
the generation-time target_misconceptions, so annotators cannot see the intended answer.
"""

import argparse
import csv
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402

DEFAULT_SEED = 20251011
HIDDEN = ("category", "adversarial_type", "source", "generator", "target_misconceptions",
          "gold", "labels", "adjudicated")


def build_rows(seed):
    questions, misconceptions, _ = catalog.load_catalog()
    by_question = {}
    for _, row, _raw in catalog.read_answers():
        if row is not None:
            by_question.setdefault(row["question_id"], []).append(row)

    max_concepts = max(len(q["expected_concepts"]) for q in questions.values())
    header = ["answer_id", "question", "expected_concepts", "allowed_misconceptions",
              "learner_answer"]
    header += ["concept_%d_status" % index for index in range(1, max_concepts + 1)]
    header += ["correctness", "misconceptions", "notes"]

    output = []
    for question_id, question in questions.items():
        rows = by_question.get(question_id, [])
        if not rows:
            continue
        shuffled = list(rows)
        random.Random("%s:%d" % (question_id, seed)).shuffle(shuffled)

        concepts = question["expected_concepts"]
        numbered = "\n".join("%d. %s" % (index, text) for index, text in enumerate(concepts, 1))
        offered = catalog.allowed_misconceptions(question, misconceptions)
        offered_text = "\n".join("%s: %s" % (m["id"], m["name"]) for m in offered)

        for row in shuffled:
            line = [row["answer_id"], question["question"], numbered, offered_text,
                    row["learner_answer"]]
            # One status cell per concept this question actually has; the rest stay empty.
            for index in range(1, max_concepts + 1):
                line.append("" if index <= len(concepts) else "n/a")
            line += ["", "", ""]
            output.append(line)
    return header, output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", default=os.path.join(catalog.DATASET_DIR, "labelling_sheet.csv"))
    arguments = parser.parse_args()

    header, rows = build_rows(arguments.seed)
    with open(arguments.out, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)

    print("wrote %s" % arguments.out)
    print("  %d rows, %d columns, seed %d" % (len(rows), len(header), arguments.seed))
    print("  hidden from annotators: %s" % ", ".join(HIDDEN))
    return 0


if __name__ == "__main__":
    sys.exit(main())
