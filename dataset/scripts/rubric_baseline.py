"""Transparent rubric-term baseline for the approved, frozen comparison."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from time import perf_counter_ns

import catalog
from import_labels import rubric_score

STOP = frozenset("a an and as at be by can does for from has have in is it of on or so that the their them they this to used using was what when which with".split())


def terms(text):
    return set(re.findall(r"[a-z][a-z0-9]+", text.casefold())) - STOP


def predict(question, answer):
    words = terms(answer)
    coverage = []
    for concept in question["expected_concepts"]:
        required = terms(concept)
        overlap = len(words & required) / len(required) if required else 0
        coverage.append("met" if overlap >= .6 else "partial" if overlap >= .3 else "not_met")
    score = rubric_score(coverage, "none")
    return {"correctness": score, "concept_coverage": coverage, "misconceptions": [],
            "skills_demonstrated": [question["skill"]] if score >= .75 else [],
            "skills_missing": [question["skill"]] if score < .75 else [],
            "evidence": "Deterministic rubric-term overlap. This baseline does not infer misconceptions."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("split", choices=["dev", "test_seen", "test_unseen"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    questions, _, splits = catalog.load_catalog()
    rows = [row for _, row, _ in catalog.read_answers(args.dataset)]
    if not rows or any(row is None for row in rows):
        parser.error("Provide valid, nonempty frozen JSONL")
    cases = [row for row in rows if row["split"] == args.split]
    if not cases or any(not row["gold"] or not row["labels"] for row in cases):
        parser.error("Approved labels are required for every case in the selected split")
    digest = sha256(args.dataset.read_bytes()).hexdigest()
    with args.output.open("x", encoding="utf-8") as output:
        for row in cases:
            question = questions[row["question_id"]]
            start = perf_counter_ns()
            prediction = predict(question, row["learner_answer"])
            latency = (perf_counter_ns() - start) / 1e6
            output.write(json.dumps({
                **{key: row[key] for key in ("answer_id", "question_id", "split", "category", "adversarial_type", "gold")},
                "dataset_sha256": digest, "skill": question["skill"], "model": "rubric-term-overlap-v1",
                "prompt": splits["rubrics_version"], "prediction": prediction, "latency_ms": latency,
            }) + "\n")


if __name__ == "__main__":
    main()
