"""Build the human-reviewed reference set for grader evaluation (the 196 held-out answers).

Usage:  python dataset/scripts/make_gold.py [--out dataset/gold/human-reviewed-v1.jsonl]

Each held-out answer was labelled by one primary reviewer (krish, yuvaraj or karishma), starting
from an LLM draft. 39 of them were also labelled blind by karishma for the agreement check.
Gold = the primary reviewer's label. On the double-labelled rows the primary is the non-karishma
label; where the two disagree, the primary label is kept and the row is flagged
(gold.disagreement = true, gold.second_label = karishma's label), so results can be reported
with or without those rows. Gold source is "human-reviewed", not "adjudicated-blind-human":
labels were LLM-assisted and the disagreements were not adjudicated.

Writes a separate file; answers.jsonl and length-probe-v1.jsonl are not changed.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402
import scoring  # noqa: E402

HELD_OUT = ("dev", "test_seen", "test_unseen", "test_probe")
BLIND = "karishma"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=os.path.join(catalog.DATASET_DIR, "gold", "human-reviewed-v1.jsonl"))
    arguments = parser.parse_args()

    questions, _, _ = catalog.load_catalog()
    probe_path = os.path.join(catalog.DATASET_DIR, "team_v1", "length-probe-v1.jsonl")
    rows = [r for path in (None, probe_path) for _, r, _ in catalog.read_answers(path) if r is not None]
    held = [r for r in rows if r["split"] in HELD_OUT]

    output, missing, flagged = [], [], []
    for row in held:
        labels = row.get("labels") or []
        if not labels:
            missing.append(row["answer_id"])
            continue
        others = [label for label in labels if label["annotator"] != BLIND]
        primary = others[0] if others else labels[0]
        second = next((label for label in labels if label is not primary and label["annotator"] == BLIND), None)
        question = questions[row["question_id"]]
        demonstrated, missing_skills = scoring.target_skill_lists(question, primary["correctness"])
        gold = {
            "source": "human-reviewed",
            "annotator": primary["annotator"],
            "concept_coverage": primary["concept_coverage"],
            "correctness": primary["correctness"],
            "misconceptions": primary["misconceptions"],
            "skills_demonstrated": demonstrated,
            "skills_missing": missing_skills,
            "notes": primary.get("notes", ""),
            "double_labelled": second is not None,
            "disagreement": bool(second) and (second["correctness"] != primary["correctness"]
                                               or set(second["misconceptions"]) != set(primary["misconceptions"])),
        }
        if second is not None:
            gold["second_label"] = {k: second[k] for k in ("annotator", "concept_coverage", "correctness", "misconceptions")}
        if gold["disagreement"]:
            flagged.append(row["answer_id"])
        output.append(dict(row, gold=gold))

    if missing:
        raise SystemExit("%d held-out rows have no human label, e.g. %s" % (len(missing), missing[:3]))
    os.makedirs(os.path.dirname(arguments.out), exist_ok=True)
    catalog.write_answers(output, arguments.out)
    by_split = {s: sum(r["split"] == s for r in output) for s in HELD_OUT}
    print("wrote %s: %d rows %s" % (arguments.out, len(output), by_split))
    print("double-labelled %d, unresolved disagreements kept as primary label: %d %s"
          % (sum(r["gold"]["double_labelled"] for r in output), len(flagged), flagged))
    return 0


if __name__ == "__main__":
    sys.exit(main())
