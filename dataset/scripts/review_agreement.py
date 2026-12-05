"""Measure independent annotation agreement and list cases for adjudication."""

import argparse
import json
from collections import Counter
from pathlib import Path

import catalog


def kappa(pairs, levels, weight):
    if not pairs:
        return None
    left = Counter(a for a, _ in pairs)
    right = Counter(b for _, b in pairs)
    count = len(pairs)
    observed = sum(weight(a, b) for a, b in pairs) / count
    expected = sum(weight(a, b) * left[a] * right[b] for a in levels for b in levels) / count**2
    return 1 - observed / expected if expected else None


def summarize(rows, first, second):
    score_pairs = []
    jaccard_scores = []
    disagreements = []
    annotated = gold_count = 0
    for row in rows:
        annotations = {label["annotator"]: label for label in row["labels"]}
        annotated += bool(annotations)
        gold_count += row["gold"] is not None
        if first not in annotations or second not in annotations:
            continue
        a, b = annotations[first], annotations[second]
        score_pairs.append((a["correctness"], b["correctness"]))
        left, right = set(a["misconceptions"]), set(b["misconceptions"])
        union = left | right
        jaccard_scores.append(len(left & right) / len(union) if union else 1.0)
        if (score_pairs[-1][0] != score_pairs[-1][1] or left != right
                or a["concept_coverage"] != b["concept_coverage"]):
            disagreements.append({
                "answer_id": row["answer_id"], "question_id": row["question_id"],
                "reviews": [a, b], "adjudicated": row.get("adjudicated", False),
            })
    paired = len(score_pairs)
    return {
        "annotators": [first, second],
        "rows": len(rows),
        "annotated_rows": annotated,
        "gold_rows": gold_count,
        "paired_rows": paired,
        "minimum_paired_rows": (len(rows) + 4) // 5,
        "pass_fail_kappa": kappa([(a >= 0.75, b >= 0.75) for a, b in score_pairs],
                                 (False, True), lambda a, b: a != b),
        "quadratic_weighted_kappa": kappa(score_pairs, catalog.ANCHORS,
                                           lambda a, b: (a - b)**2),
        "score_mae": sum(abs(a - b) for a, b in score_pairs) / paired if paired else None,
        "mean_misconception_jaccard": sum(jaccard_scores) / paired if paired else None,
        "disagreements": disagreements,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first")
    parser.add_argument("second")
    parser.add_argument("--answers", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.first == args.second:
        parser.error("provide two distinct annotator IDs")
    rows = [row for _, row, _ in catalog.read_answers(args.answers)]
    if not rows or any(row is None for row in rows):
        parser.error("provide a nonempty, valid answers JSONL")
    report = json.dumps(summarize(rows, args.first, args.second), ensure_ascii=False, indent=2)
    if args.out:
        with args.out.open("x", encoding="utf-8") as output:
            output.write(report + "\n")
    else:
        print(report)


if __name__ == "__main__":
    main()
