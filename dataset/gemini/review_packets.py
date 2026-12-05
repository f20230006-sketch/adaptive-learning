"""Generate separate offline packets for blind calibration or AI-assisted review."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

from annotation import CORPUS_HASH, HERE, calibration, catalog, corpus, payload, validated
from annotate_gemini import read_json
from audit_run import approved_references
from export_labelling_sheet import DEFAULT_SEED, build_rows


def write_packet(path, template, packet):
    blob = json.dumps(packet, ensure_ascii=False).replace("<", "\\u003c")
    path.write_text(template.replace("{{PACKET}}", blob), encoding="utf-8")


def blind(out, assignment_file):
    rows = corpus()
    ids = calibration(rows)
    header, csv_rows = build_rows(DEFAULT_SEED)
    source = {cells[0]: cells for cells in csv_rows}
    questions, labels, _ = catalog.load_catalog()
    with assignment_file.open(encoding="utf-8-sig", newline="") as stream:
        assignment = {row["answer_id"]: row["primary"] for row in csv.DictReader(stream)}
    template = (HERE.parent / "scripts/reviewer_packet.html").read_text(encoding="utf-8")
    out.mkdir(parents=True, exist_ok=True)
    for reviewer in sorted({assignment[aid] for aid in ids}):
        records = []
        for aid in ids:
            if assignment[aid] != reviewer:
                continue
            question = questions[rows[aid]["question_id"]]
            records.append({"id": aid, "question": question["question"], "answer": rows[aid]["learner_answer"],
                            "concepts": question["expected_concepts"],
                            "allowed": [{k: m[k] for k in ("id", "name", "description")}
                                        for m in catalog.allowed_misconceptions(question, labels)],
                            "csv": source[aid] + ["", ""]})
        packet = {"id": "v4-calibration-blind-" + reviewer, "header": header + ["evidence", "cap"], "rows": records}
        write_packet(out / f"{reviewer}-calibration-blind.html", template, packet)


def assisted(output, silver, queue, reviewer, references):
    if not reviewer.strip():
        raise ValueError("Reviewer ID is required")
    rows = corpus()
    questions, labels, _ = catalog.load_catalog()
    reference = approved_references(references, calibration(rows), questions, labels, rows)
    priorities = read_json(queue)
    order = {item["answer_id"]: (i, item["reasons"]) for i, item in enumerate(priorities)}
    records = []
    seen = set()
    for line in silver.read_text(encoding="utf8").splitlines():
        record = json.loads(line)
        aid = record["answer_id"]
        row = rows[aid]
        if (row["split"] not in {"dev", "train"} or record["split"] != row["split"]
                or record["dataset_sha256"] != CORPUS_HASH or aid in seen
                or record["provenance"] != "gemini_annotation_assistance" or record["training_eligible"] is not False):
            raise ValueError("Assisted packet accepts only unique V4 train/dev suggestions")
        if row["split"] == "dev" and aid not in reference:
            raise ValueError("Seal the blind human reference for every dev case before exposing suggestions")
        seen.add(aid)
        item = payload(row, questions, labels)
        for key in ("annotation", "verification"):
            if record[key] is not None:
                grade = validated({k: v for k, v in record[key].items() if k not in {"correctness", "cap"}}, item)
                if grade != record[key]:
                    raise ValueError("Altered suggestion")
        records.append({**item, "original": record,
                        "flags": order.get(aid, (len(order), record["disagreement"]))[1]})
    records.sort(key=lambda item: order.get(item["answer_id"], (len(order), []))[0])
    packet = {"mode": "ai-assisted", "reviewer": reviewer, "dataset_sha256": CORPUS_HASH, "rows": records,
              "id": sha256(silver.read_bytes() + reviewer.encode()).hexdigest()[:20]}
    write_packet(output, (HERE / "assisted-review.html").read_text(encoding="utf-8"), packet)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    split = sub.add_parser("blind")
    split.add_argument("output", type=Path)
    split.add_argument("assignments", type=Path)
    help = sub.add_parser("assisted")
    help.add_argument("output", type=Path)
    help.add_argument("silver", type=Path)
    help.add_argument("queue", type=Path)
    help.add_argument("--reviewer", required=True)
    help.add_argument("--references", type=Path)
    a = parser.parse_args()
    if a.mode == "blind":
        blind(a.output, a.assignments)
    else:
        assisted(a.output, a.silver, a.queue, a.reviewer, a.references)


if __name__ == "__main__":
    main()
