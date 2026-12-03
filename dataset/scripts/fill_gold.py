"""Fill each row's gold from its labels (docs/DATASET_GUIDE.md section 6 steps 6-7).

Usage:  python dataset/scripts/fill_gold.py [--dry-run] [--no-llm-evidence]

Priority per row:
  1. a label by annotator "adjudicated"            -> gold, adjudicated=true
  2. two or more human labels that agree           -> gold, adjudicated=true
     two or more that disagree                     -> reported, gold left empty (adjudicate them)
  3. exactly one human label                       -> gold
  4. only "llm_prelabel", and split is train       -> silver gold (gold.source = "llm_silver")
     only "llm_prelabel", held-out split           -> reported, gold left empty (a human must check it)

skills_demonstrated / skills_missing come from the auto-fill rule. evidence is reused from the
pre-label cache when gold matches the LLM label; otherwise a short evidence line is drafted by
the LLM from the gold labels (spot-check 20% of these, per the guide).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402
import scoring  # noqa: E402
from groq_client import PRELABEL_MODEL, ChatClient, parse_json_object  # noqa: E402
from prelabel import CACHE, HELD_OUT  # noqa: E402

MACHINE = "llm_prelabel"
ADJUDICATED = "adjudicated"

EVIDENCE_SYSTEM = """Write the evidence line for a graded ML answer. One or two sentences, no quotes
from the learner answer, saying which expected concepts were covered or missed and any wrong belief.
Return only JSON: {"evidence": "..."}"""


def same(a, b):
    return a["correctness"] == b["correctness"] and set(a["misconceptions"]) == set(b["misconceptions"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-llm-evidence", action="store_true")
    arguments = parser.parse_args()

    questions, _, _ = catalog.load_catalog()
    rows = [row for _, row, _ in catalog.read_answers() if row is not None]
    cache = {}
    if os.path.exists(CACHE):
        with open(CACHE, "r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    item = json.loads(line)
                    cache[item["answer_id"]] = item.get("label")

    client = None
    counts = {"adjudicated": 0, "agreed": 0, "single_human": 0, "llm_silver": 0}
    disagreements, unchecked, drafted = [], [], 0

    for row in rows:
        labels = row.get("labels") or []
        humans = [l for l in labels if l["annotator"] not in (MACHINE, ADJUDICATED)]
        adjudicated = [l for l in labels if l["annotator"] == ADJUDICATED]
        machine = [l for l in labels if l["annotator"] == MACHINE]

        chosen, source, was_adjudicated = None, None, False
        if adjudicated:
            chosen, source, was_adjudicated = adjudicated[0], "adjudicated", True
        elif len(humans) >= 2:
            if all(same(humans[0], other) for other in humans[1:]):
                chosen, source, was_adjudicated = humans[0], "agreed", True
            else:
                disagreements.append(row["answer_id"])
        elif len(humans) == 1:
            chosen, source = humans[0], "single_human"
        elif machine and row["split"] not in HELD_OUT:
            chosen, source = machine[0], "llm_silver"
        elif machine:
            unchecked.append(row["answer_id"])

        if chosen is None:
            row["gold"] = None
            row["adjudicated"] = False
            continue
        counts[source] += 1

        question = questions[row["question_id"]]
        demonstrated, missing = scoring.target_skill_lists(question, chosen["correctness"])
        llm = cache.get(row["answer_id"])
        evidence = ""
        if llm and llm.get("evidence") and same(llm, chosen):
            evidence = llm["evidence"]
        elif not arguments.no_llm_evidence and not arguments.dry_run:
            client = client or ChatClient(PRELABEL_MODEL)
            text, _ = client.complete(EVIDENCE_SYSTEM, json.dumps({
                "question": question["question"],
                "expected_concepts": question["expected_concepts"],
                "concept_coverage": chosen["concept_coverage"],
                "correctness": chosen["correctness"],
                "misconceptions": chosen["misconceptions"],
                "learner_answer": row["learner_answer"],
            }, ensure_ascii=False))
            evidence = ((parse_json_object(text) or {}).get("evidence") or "").strip()
            drafted += 1
        gold = {
            "concept_coverage": chosen["concept_coverage"],
            "correctness": chosen["correctness"],
            "misconceptions": chosen["misconceptions"],
            "skills_demonstrated": demonstrated,
            "skills_missing": missing,
            "evidence": evidence,
        }
        if source == "llm_silver":
            gold["source"] = "llm_silver"
        row["gold"] = gold
        row["adjudicated"] = was_adjudicated

    print("gold filled: %s" % ", ".join("%s %d" % item for item in counts.items()))
    print("evidence drafted by LLM: %d (spot-check about 20%%)" % drafted)
    if disagreements:
        print("%d rows need adjudication (add an 'adjudicated' label): %s"
              % (len(disagreements), ", ".join(disagreements)))
    if unchecked:
        print("%d held-out rows only have the LLM label; a human must review them: %s"
              % (len(unchecked), ", ".join(unchecked[:20]) + (" ..." if len(unchecked) > 20 else "")))
    if arguments.dry_run:
        print("dry run, answers.jsonl untouched")
        return 0
    catalog.write_answers(rows)
    print("updated answers.jsonl; now run validate_dataset.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
