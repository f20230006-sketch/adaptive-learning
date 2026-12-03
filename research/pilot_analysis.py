"""Summarize approved de-identified learner pre/post records without fabricating missing pairs."""
import argparse
import csv
import json
from pathlib import Path
from random import Random
from statistics import mean


def summarize(rows):
    groups = {}
    for condition in sorted({row["condition"] for row in rows}):
        group = [row for row in rows if row["condition"] == condition]
        paired = [row for row in group if row["pre_score"] and row["post_score"]]
        gains = [float(row["post_score"]) - float(row["pre_score"]) for row in paired]
        rng = Random(20261125)
        samples = sorted(mean(rng.choices(gains, k=len(gains))) for _ in range(2000)) if gains else []
        groups[condition] = {
            "enrolled": len(group), "complete_pairs": len(paired), "incomplete": len(group) - len(paired),
            "mean_gain": mean(gains) if gains else None,
            "gain_bootstrap_ci_95": [samples[49], samples[1949]] if len(gains) > 1 else None,
            "mean_seconds": mean(float(r["seconds"]) for r in paired if r["seconds"])
            if any(r["seconds"] for r in paired) else None,
            "mean_questions": mean(float(r["questions"]) for r in paired if r["questions"])
            if any(r["questions"] for r in paired) else None,
        }
    a = groups.get("targeted", {}).get("mean_gain")
    b = groups.get("comparison", {}).get("mean_gain")
    return {"participants": len(rows), "groups": groups,
            "targeted_minus_comparison_mean_gain": a - b if a is not None and b is not None else None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("--approved", action="store_true", required=True,
                        help="Confirm that only consented, approved de-identified records are supplied")
    args = parser.parse_args()
    with args.records.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if (len({row["participant_id"] for row in rows}) != len(rows)
            or any(not row["participant_id"] or row["consent"] != "yes"
                   or row["condition"] not in {"targeted", "comparison"} for row in rows)):
        parser.error("Expected distinct anonymous IDs, documented consent and a valid assignment")
    print(json.dumps(summarize(rows), indent=2))
