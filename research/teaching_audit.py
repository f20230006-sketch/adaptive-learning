"""Extract expert-review rows and mechanical leakage checks from an actual rehearsal."""
import argparse
import csv
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dataset" / "scripts"))
import catalog


def normalize(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def audit(rehearsal):
    questions, misconceptions, _ = catalog.load_catalog()
    for learner, data in rehearsal["learners"].items():
        for item in data["steps"]:
            if not item["hint"]:
                continue
            current = questions[item["question"]["id"]]
            next_step = item["next_question"]
            follow = questions[next_step["id"]] if next_step else None
            exact = [c for c in follow["expected_concepts"]
                     if normalize(c) and normalize(c) in normalize(item["hint"])] if follow else []
            labels = item["evaluation"]["misconceptions"]
            linked = [mid for mid in labels if follow and follow["id"] in misconceptions[mid]["questions"]]
            yield {"scripted_learner": learner, "question_id": current["id"], "learner_answer": item["answer"],
                   "hint": item["hint"], "diagnosed_labels": " | ".join(labels),
                   "followup_id": follow["id"] if follow else "",
                   "same_skill": bool(follow and follow["skill"] == current["skill"]),
                   "catalog_link_to_diagnosis": " | ".join(linked), "exact_followup_phrase_flags": " | ".join(exact),
                   "expert_factuality": "", "expert_relevance": "", "expert_personalization": "",
                   "expert_clarity": "", "expert_misconception_correction": "",
                   "expert_alignment": "", "expert_answer_leakage": ""}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rehearsal", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    found = list(audit(json.loads(args.rehearsal.read_text(encoding="utf-8"))))
    if not found:
        raise SystemExit("The rehearsal supplied no generated hints")
    with args.output.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(found[0]))
        writer.writeheader()
        writer.writerows(found)
