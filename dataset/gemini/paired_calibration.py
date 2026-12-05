"""Prepare paired blind calibration and validate private returns without mutating the corpus."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from annotation import calibration, catalog, corpus, rubric_score
from annotate_gemini import write_json
from export_labelling_sheet import DEFAULT_SEED, build_rows
from import_labels import parse_correctness, parse_misconceptions
from review_agreement import summarize
from review_packets import HERE, write_packet


def prepare(assignments, destination):
    rows = corpus()
    ids = calibration(rows)
    with assignments.open(encoding="utf-8-sig", newline="") as stream:
        original = {r["answer_id"]: r for r in csv.DictReader(stream)}
    reviewers = sorted({r["primary"] for r in original.values()})
    if len(reviewers) != 3:
        raise ValueError("Expected three named reviewers")
    # Preserve the original primary plus any original calibration double assignments.
    assigned = {aid: {"primary": original[aid]["primary"], "secondary": original[aid]["secondary"]} for aid in ids}
    loads = Counter(r["primary"] for r in assigned.values())
    loads.update(r["secondary"] for r in assigned.values() if r["secondary"])
    for pair in assigned.values():
        if not pair["secondary"]:
            pair["secondary"] = min((n for n in reviewers if n != pair["primary"]), key=lambda n: (loads[n], n))
            loads[pair["secondary"]] += 1
        if pair["primary"] == pair["secondary"]:
            raise ValueError("A paired review must have two distinct annotators")
    fields, records = build_rows(DEFAULT_SEED)
    cells = {r[0]: r for r in records}
    questions, labels, _ = catalog.load_catalog()
    template = (HERE.parent / "scripts/reviewer_packet.html").read_text(encoding="utf-8")
    packets = destination / "reviewer-packets"
    packets.mkdir(parents=True, exist_ok=True)
    write_json(destination / "coordinator-assignments.json", assigned)
    for reviewer in reviewers:
        records = []
        for aid in ids:
            if reviewer not in assigned[aid].values():
                continue
            question = questions[rows[aid]["question_id"]]
            records.append({"id": aid, "question": question["question"], "answer": rows[aid]["learner_answer"],
                            "concepts": question["expected_concepts"],
                            "allowed": [{k: m[k] for k in ("id", "name", "description")}
                                        for m in catalog.allowed_misconceptions(question, labels)],
                            "csv": cells[aid] + ["", ""]})
        write_packet(packets / (reviewer + "-paired-calibration.html"), template,
                     {"id": "v4-paired-blind-" + reviewer, "header": fields + ["evidence", "cap"], "rows": records})
    return assigned


def intake(assigned, directory):
    rows = corpus()
    questions, labels, _ = catalog.load_catalog()
    if set(assigned) != set(calibration(rows)) or any(not p["secondary"] or p["primary"] == p["secondary"]
                                                    for p in assigned.values()):
        raise ValueError("Expected the fixed 17 paired calibration assignments")
    incoming = defaultdict(dict)
    for name in sorted({n for p in assigned.values() for n in p.values()}):
        path = directory / (name + ".csv")
        if not path.is_file():
            continue
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for r in csv.DictReader(stream):
                aid = r["answer_id"]
                if aid not in assigned or name not in assigned[aid].values() or name in incoming[aid]:
                    raise ValueError(f"{name}: unassigned, duplicate or non-calibration case")
                question = questions[rows[aid]["question_id"]]
                coverage = [r[f"concept_{idx}_status"].strip() for idx in range(1, len(question["expected_concepts"]) + 1)]
                cap = r["cap"].strip()
                offered = {m["id"] for m in catalog.allowed_misconceptions(question, labels)}
                errors = []
                score = parse_correctness(r["correctness"], aid, errors)
                selected = parse_misconceptions(r["misconceptions"], offered, aid, errors)
                if (errors or not r["evidence"].strip() or set(coverage) - set(catalog.COVERAGE_STATUSES)
                        or cap not in {"none", "core misconception", "other incorrect claim"}
                        or bool(selected) != (cap == "core misconception") or score != rubric_score(coverage, cap)):
                    raise ValueError(f"{name}: invalid rubric entry on {aid}")
                incoming[aid][name] = {"annotator": name, "concept_coverage": coverage, "correctness": score,
                                       "misconceptions": selected, "cap": cap, "evidence": r["evidence"].strip(),
                                       "notes": r["notes"].strip()}
    agreement_rows = []
    for aid, pair in assigned.items():
        reviews = [{**incoming[aid][name], "annotator": role, "reviewer": name}
                   for role, name in pair.items() if name in incoming[aid]]
        agreement_rows.append({**rows[aid], "labels": reviews})
    status = summarize(agreement_rows, "primary", "secondary")
    status["minimum_paired_rows"] = len(assigned)
    status["received_judgments"] = sum(len(items) for items in incoming.values())
    status["planned_judgments"] = 2 * len(assigned)
    status["provenance"] = "pre-adjudication blind intake"
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("assignments", type=Path)
    prep.add_argument("destination", type=Path)
    review = sub.add_parser("status")
    review.add_argument("pair_assignments", type=Path)
    review.add_argument("returns_dir", type=Path)
    review.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.assignments, args.destination)
    else:
        assigned = json.loads(args.pair_assignments.read_text(encoding="utf-8"))
        write_json(args.output, intake(assigned, args.returns_dir))


if __name__ == "__main__":
    main()
