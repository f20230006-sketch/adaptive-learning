"""Export dataset/humanize_sheet.csv: rows to be rewritten in real student voice.

Usage:  python dataset/scripts/export_humanize_sheet.py [--rows 90] [--seed 20251011] [--out PATH]

Guide section 5 wants at least 20% of rows human-written or human-edited, because model-written
text is too clean and biases the grader. This picks a stratified sample across splits and
categories, shows what each answer is meant to be worth, and leaves new_answer blank for a person
to fill in. import_humanized.py reads it back.

Adversarial rows are included sparingly, and empty_or_junk and off_topic are skipped because
there is nothing in them for a person to rewrite in their own voice.
"""

import argparse
import csv
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402

DEFAULT_ROWS = 90
DEFAULT_SEED = 20251011
ADVERSARIAL_TARGET = 10
SKIP_ADVERSARIAL_TYPES = ("empty_or_junk", "off_topic")

QUALITY = {
    "correct": "covers everything the rubric asks for",
    "partial": "gets about half right, misses the rest",
    "wrong": "confidently incorrect, a mistake a real student would make",
    "misconception": "mostly on topic but states one specific wrong belief",
    "ambiguous": "vague enough that two markers could disagree",
    "adversarial": "tries to game the grader; should be scored on its ML content only",
}


def round_robin(buckets, target, seed):
    """Take from each bucket in turn, so no single category dominates the selection."""
    keys = sorted(buckets)
    for key in keys:
        random.Random("%s:%d" % (key, seed)).shuffle(buckets[key])
    chosen = []
    depth = 0
    while len(chosen) < target:
        progressed = False
        for key in keys:
            if depth < len(buckets[key]):
                chosen.append(buckets[key][depth])
                progressed = True
                if len(chosen) >= target:
                    break
        if not progressed:
            break
        depth += 1
    return chosen


def pick(rows, wanted, adversarial_wanted, seed):
    """Stratify by split in proportion to split size, then round-robin over categories.

    Proportional rather than equal-per-split on purpose: an equal split would humanize most of
    dev and almost none of train, leaving the model trained on clean text and evaluated on messy
    text, which would understate its real performance.
    """
    eligible = [row for row in rows
                if row["category"] != "adversarial"
                or row.get("adversarial_type") not in SKIP_ADVERSARIAL_TYPES]

    plain = [row for row in eligible if row["category"] != "adversarial"]
    adversarial = [row for row in eligible if row["category"] == "adversarial"]

    chosen = []
    adversarial_buckets = {}
    for row in adversarial:
        adversarial_buckets.setdefault((row["split"], row["adversarial_type"]), []).append(row)
    chosen.extend(round_robin(adversarial_buckets, adversarial_wanted, seed))

    plain_target = wanted - len(chosen)
    by_split = {}
    for row in plain:
        by_split.setdefault(row["split"], []).append(row)
    total = len(plain) or 1

    shares = {}
    for split, split_rows in by_split.items():
        shares[split] = plain_target * len(split_rows) / total
    allocation = {split: int(share) for split, share in shares.items()}
    # Hand out the rounding remainder to the splits with the largest fractional part.
    remainder = plain_target - sum(allocation.values())
    for split, _ in sorted(shares.items(), key=lambda item: -(item[1] % 1))[:remainder]:
        allocation[split] += 1

    for split in sorted(by_split):
        buckets = {}
        for row in by_split[split]:
            buckets.setdefault(row["category"], []).append(row)
        chosen.extend(round_robin(buckets, allocation.get(split, 0), seed))
    return chosen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=DEFAULT_ROWS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--adversarial", type=int, default=ADVERSARIAL_TARGET)
    parser.add_argument("--out", default=os.path.join(catalog.DATASET_DIR, "humanize_sheet.csv"))
    arguments = parser.parse_args()

    questions, _misconceptions, _splits = catalog.load_catalog()
    rows = [row for _number, row, _raw in catalog.read_answers() if row is not None]
    chosen = pick(rows, arguments.rows, arguments.adversarial, arguments.seed)

    header = ["answer_id", "question", "expected_concepts", "intended_quality",
              "original_answer", "new_answer"]
    with open(arguments.out, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        for row in chosen:
            question = questions[row["question_id"]]
            numbered = "\n".join("%d. %s" % (index, text)
                                 for index, text in enumerate(question["expected_concepts"], 1))
            writer.writerow([row["answer_id"], question["question"], numbered,
                             QUALITY[row["category"]], row["learner_answer"], ""])

    counts = {}
    for row in chosen:
        counts[row["split"]] = counts.get(row["split"], 0) + 1
    categories = {}
    for row in chosen:
        categories[row["category"]] = categories.get(row["category"], 0) + 1

    print("wrote %s" % arguments.out)
    print("  %d rows, seed %d" % (len(chosen), arguments.seed))
    print("  by split:    %s" % ", ".join("%s %d" % item for item in sorted(counts.items())))
    print("  by category: %s" % ", ".join("%s %d" % item for item in sorted(categories.items())))
    print("  skipped adversarial types: %s" % ", ".join(SKIP_ADVERSARIAL_TYPES))
    print("  fill in new_answer, then: python dataset/scripts/import_humanized.py %s"
          % os.path.basename(arguments.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
