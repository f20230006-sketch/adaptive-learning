"""Report assigned-review agreement or freeze explicitly approved gold decisions."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

import catalog
from import_labels import rubric_score
from review_agreement import summarize
from validate_dataset import check_near_duplicates, check_rows


def load_assignments(path, rows):
    with path.open(encoding="utf-8", newline="") as stream:
        assignments = list(csv.DictReader(stream))
    by_id = {row["answer_id"]: row for row in assignments}
    if len(by_id) != len(assignments) or set(by_id) != {row["answer_id"] for row in rows}:
        raise ValueError("Assignments must cover all answer IDs once")
    if any(not row["primary"] or row["secondary"] == row["primary"] for row in assignments):
        raise ValueError("Each assigned second reviewer must differ from the primary")
    return by_id


def agreement(rows, assignments):
    questions, _, _ = catalog.load_catalog()
    paired = []
    for row in rows:
        assignment = assignments[row["answer_id"]]
        annotators = {label["annotator"]: label for label in row["labels"]}
        if assignment["secondary"] and {assignment["primary"], assignment["secondary"]} <= annotators.keys():
            reviews = [{**annotators[assignment[key]], "annotator": key} for key in ("primary", "secondary")]
            paired.append({**row, "labels": reviews})
    original = {row["answer_id"]: row["labels"] for row in rows}
    report = summarize(paired, "primary", "secondary")
    report["rows"] = len(rows)
    report["minimum_paired_rows"] = (len(rows) + 4) // 5
    report["annotated_rows"] = sum(bool(r["labels"]) for r in rows)
    report["gold_rows"] = sum(r["gold"] is not None for r in rows)
    for item in report["disagreements"]:
        item["reviews"] = original[item["answer_id"]]
    for name, key in (
        ("by_skill", lambda row: questions[row["question_id"]]["skill"]),
        ("by_category", lambda row: row["category"]),
    ):
        report[name] = {}
        for subgroup in sorted(set(map(key, paired))):
            subset = [row for row in paired if key(row) == subgroup]
            if len(subset) >= 5:
                stats = summarize(subset, "primary", "secondary")
                report[name][subgroup] = {k: stats[k] for k in (
                    "paired_rows", "pass_fail_kappa", "quadratic_weighted_kappa",
                    "score_mae", "mean_misconception_jaccard")}
    return report


def freeze(rows, assignments, report, approved, destination):
    questions, misconceptions, splits = catalog.load_catalog()
    data_dir = Path(catalog.DATA_DIR)
    skills = {r["id"]: r for r in catalog._read_json(data_dir / "skills.json")["skills"]}
    if any(report[metric] is None or report[metric] < .7 for metric in (
            "pass_fail_kappa", "quadratic_weighted_kappa", "mean_misconception_jaccard")):
        raise ValueError("Record a complete agreement round meeting the guide's kappa and Jaccard targets")
    if report["paired_rows"] < report["minimum_paired_rows"]:
        raise ValueError("The assigned blind overlap is incomplete")
    decisions = [json.loads(line) for line in approved.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_id = {record["answer_id"]: record for record in decisions}
    if len(by_id) != len(decisions) or set(by_id) != {row["answer_id"] for row in rows}:
        raise ValueError("Provide one explicit signed-off gold decision per answer")
    for row in rows:
        aid = row["answer_id"]
        assignment = assignments[aid]
        decision = by_id[aid]
        if not decision["approved_by"].strip():
            raise ValueError(f"{aid}: named human approval is required")
        actual = {label["annotator"] for label in row["labels"]}
        required = {assignment["primary"], assignment["secondary"]} - {""}
        if not required <= actual or (assignment["secondary"] and not decision["adjudication_note"].strip()):
            raise ValueError(f"{aid}: assigned reviews or adjudication rationale missing")
        gold = decision["gold"]
        question = questions[row["question_id"]]
        target = question["skill"]
        coverage = gold["concept_coverage"]
        labels = gold["misconceptions"]
        cap = decision["cap"]
        if (len(coverage) != len(question["expected_concepts"]) or set(coverage) - set(catalog.COVERAGE_STATUSES)
                or gold["correctness"] != rubric_score(coverage, cap) or (labels and cap != "core misconception")
                or not gold["evidence"].strip()
                or set(labels) - {entry["id"] for entry in catalog.allowed_misconceptions(question, misconceptions)}):
            raise ValueError(f"{aid}: gold violates the frozen rubric")
        allowed, pending = set(), [target]
        while pending:
            skill = pending.pop()
            if skill not in allowed:
                allowed.add(skill)
                pending.extend(skills[skill]["prerequisites"])
        demonstrated, missing = set(gold["skills_demonstrated"]), set(gold["skills_missing"])
        expected_side = demonstrated if gold["correctness"] >= .75 else missing
        if demonstrated & missing or (demonstrated | missing) - allowed or target not in expected_side:
            raise ValueError(f"{aid}: invalid demonstrated or missing skill IDs")
        row["gold"] = gold
        row["adjudicated"] = bool(assignment["secondary"])
    training_counts = {label: 0 for label in misconceptions}
    all_counts = {label: 0 for label in misconceptions}
    for row in rows:
        for label in set(row["gold"]["misconceptions"]):
            all_counts[label] += 1
            if row["split"] == "train":
                training_counts[label] += 1
    low_coverage = [label for label in misconceptions if training_counts[label] < 2 or all_counts[label] < 3]
    if low_coverage:
        raise ValueError("Gold coverage below the rubric target for: " + ", ".join(low_coverage))
    numbered = list(enumerate(rows, 1))
    duplicate_errors, _ = check_near_duplicates(numbered)
    errors = check_rows(numbered, questions, misconceptions, splits) + duplicate_errors
    if errors:
        raise ValueError("Frozen dataset validation failed:\n" + "\n".join(errors))
    from shutil import copy2
    destination.mkdir(parents=True, exist_ok=False)
    catalog.write_answers(rows, destination / "answers.jsonl")
    (destination / "splits.json").write_text(
        json.dumps({**splits, "frozen": True}, indent=2) + "\n", encoding="utf-8")
    for filename in ("questions.json", "skills.json", "misconceptions.json"):
        copy2(data_dir / filename, destination)
    copy2(approved, destination / "approved-decisions.jsonl")
    (destination / "pre-adjudication-agreement.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8")
    files = {file.name: sha256(file.read_bytes()).hexdigest() for file in sorted(destination.iterdir())}
    (destination / "manifest.json").write_text(
        json.dumps({"version": "dataset-v1", "rows": len(rows), "sha256": files}, indent=2) + "\n",
        encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assignments", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--approved", type=Path)
    parser.add_argument("--freeze-out", type=Path)
    args = parser.parse_args()
    if bool(args.approved) != bool(args.freeze_out):
        parser.error("Provide both --approved and --freeze-out to create a freeze")
    rows = [row for _, row, _ in catalog.read_answers()]
    assignments = load_assignments(args.assignments, rows)
    report = agreement(rows, assignments)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.approved:
        freeze(rows, assignments, report, args.approved, args.freeze_out)


if __name__ == "__main__":
    main()
