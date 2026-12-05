"""Generate independent, resumable browser-based annotation packets."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from random import Random

import catalog
from export_labelling_sheet import DEFAULT_SEED, build_rows

REVIEWERS = ("yuvaraj", "krish", "karishma")


def assign(rows):
    rng = Random(DEFAULT_SEED)
    strata = defaultdict(list)
    for row in rows:
        strata[row["split"], row["category"]].append(row)
    primary, secondary = {}, {}
    order = []
    for key in sorted(strata):
        group = strata[key]
        rng.shuffle(group)
        order.extend(group)
    loads = Counter()
    for row in order:
        known = [label["annotator"] for label in row["labels"]]
        existing = next((reviewer for reviewer in known if reviewer in REVIEWERS), None)
        reviewer = existing or min(REVIEWERS, key=lambda name: loads[name])
        primary[row["answer_id"]] = reviewer
        loads[reviewer] += 1
    loads.clear()
    target = (len(rows) + 4) // 5
    interleaved = [strata[key][i] for i in range(max(map(len, strata.values())))
                   for key in sorted(strata) if i < len(strata[key])]
    for row in interleaved:
        aid = row["answer_id"]
        candidates = [name for name in REVIEWERS if name != primary[aid]]
        known = {label["annotator"] for label in row["labels"]}
        reviewer = min(candidates, key=lambda name: (name not in known, loads[name]))
        secondary[aid] = reviewer
        loads[reviewer] += 1
        if len(secondary) == target:
            break
    return primary, secondary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--priority", action="store_true",
                        help="Review development and held-out cases first without exposing split labels")
    args = parser.parse_args()
    rows = [row for _, row, _ in catalog.read_answers()]
    if not rows or not all(rows):
        parser.error("Validate answers.jsonl before assigning reviews")
    primary, secondary = assign(rows)
    questions, misconceptions, _ = catalog.load_catalog()
    by_id = {row["answer_id"]: row for row in rows}
    header, sheet = build_rows(DEFAULT_SEED)
    if args.priority:
        def priority(cells):
            aid = cells[0]
            return by_id[aid]["split"] == "train", aid not in secondary

        sheet.sort(key=priority)
    header += ["evidence", "cap"]
    template = Path(__file__).with_name("reviewer_packet.html").read_text(encoding="utf-8")
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "assignments.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["answer_id", "primary", "secondary"])
        writer.writerows((aid, name, secondary.get(aid, "")) for aid, name in sorted(primary.items()))
    for reviewer in REVIEWERS:
        for role, assignments in (("primary", primary), ("secondary", secondary)):
            records = []
            for cells in sheet:
                aid = cells[0]
                if assignments.get(aid) != reviewer or any(
                        label["annotator"] == reviewer for label in by_id[aid]["labels"]):
                    continue
                question = questions[by_id[aid]["question_id"]]
                records.append({
                    "id": aid, "question": question["question"],
                    "answer": by_id[aid]["learner_answer"], "concepts": question["expected_concepts"],
                    "allowed": [{k: m[k] for k in ("id", "name", "description")}
                                for m in catalog.allowed_misconceptions(question, misconceptions)],
                    "csv": cells + ["", ""],
                })
            packet = {"id": f"{reviewer}-{role}", "header": header, "rows": records}
            # Embedded learner text must never break out of the inert script element.
            blob = json.dumps(packet, ensure_ascii=False).replace("<", "\\u003c")
            (args.out / f"{reviewer}-{role}.html").write_text(
                template.replace("{{PACKET}}", blob), encoding="utf-8")
            print(f"{packet['id']}: {len(records)} pending")


if __name__ == "__main__":
    main()
