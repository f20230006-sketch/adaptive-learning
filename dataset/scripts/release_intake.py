"""Private coordination of exact-version reviewer CSVs and explicit reference approvals."""
import argparse
from collections import Counter
import csv
from datetime import date
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import tempfile

import catalog
import grader_prompt
from import_labels import rubric_score
from export_labelling_sheet import DEFAULT_SEED, build_rows
from unified_dataset import candidates, text_hash
from unified_review import REVIEWERS, agreement, intake

PACKET = re.compile(r'<script id="packet" type="application/json">(.*?)</script>', re.S)
TEXT_FIELDS = {"answer_id", "question", "expected_concepts", "allowed_misconceptions",
               "learner_answer", "review_mode", "answer_version"}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def packet(path):
    match = PACKET.search(path.read_text(encoding="utf8"))
    if not match:
        raise ValueError(f"No archived reviewer packet in {path.name}")
    return json.loads(match.group(1))


def reviewer_of(data):
    matches = [name for name in REVIEWERS if name in data["id"].split("-")]
    if len(matches) != 1:
        raise ValueError("Packet identity does not contain exactly one reviewer")
    return matches[0]


def decode_cell(text):
    return text[1:] if len(text) > 1 and text[0] == "'" and text[1] in "=+@-" else text


def frozen_packet_rows():
    header, rows = build_rows(DEFAULT_SEED, candidates().values())
    return {row[0]: dict(zip(header, row)) for row in rows}


def rubric_matches(archived, current):
    return all(archived.get(key) == current.get(key)
               for key in ("question", "expected_concepts", "allowed_misconceptions"))


def reconcile(plan, packet_paths):
    canonical = candidates()
    rubrics = frozen_packet_rows()
    matches = {name: {} for name in REVIEWERS}
    breakdown = []
    for path in packet_paths:
        data = packet(path)
        reviewer = reviewer_of(data)
        assigned = 0
        for row in data["rows"]:
            identity = row["id"]
            pair = plan.get(identity, {})
            if (reviewer in (pair.get("primary"), pair.get("secondary"))
                    and row["answer"] == canonical[identity]["learner_answer"]
                    and rubric_matches(dict(zip(data["header"], row["csv"])), rubrics[identity])):
                matches[reviewer].setdefault(identity, []).append(data["id"])
                assigned += 1
        breakdown.append({"packet": data["id"], "rows": len(data["rows"]), "same_reviewer_and_text": assigned})
    return {"packets": breakdown, "distinct_overlaps": {k: len(v) for k, v in matches.items()}, "matches": matches}


def archive_return(source, path, reviewer, exposure, vault):
    data = packet(path)
    if reviewer != reviewer_of(data):
        raise ValueError("The reviewer does not match the archived packet")
    raw = source.read_bytes()
    digest = sha256(raw).hexdigest()
    vault.mkdir(parents=True, exist_ok=True)
    entry = vault / f"{reviewer}-{digest}"
    entry.mkdir()
    (entry / "submission.csv").write_bytes(raw)
    provenance = {"status": "validating", "packet": data["id"], "reviewer": reviewer, "exposure": exposure,
                  "csv_sha256": digest, "packet_sha256": sha256(path.read_bytes()).hexdigest(), "rubric": "rubrics-v1"}
    try:
        check_return(data, raw, exposure)
        reviews = parse_return(data, raw, digest, reviewer, exposure, vault)
        (entry / "reviews.jsonl").write_text("".join(json.dumps(row) + "\n" for row in reviews), encoding="utf8")
        provenance.update(status="accepted", count=len(reviews))
    except (ValueError, KeyError) as exc:
        provenance.update(status="rejected", error=str(exc))
        raise
    finally:
        (entry / "receipt.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf8")
    return provenance


def check_return(data, raw, exposure):
    fields = data["header"]
    csv_data = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if csv_data.fieldnames != fields:
        raise ValueError("CSV header differs from archived packet format")
    originals = {row["id"]: dict(zip(fields, row["csv"])) for row in data["rows"]}
    seen = set()
    rubrics = frozen_packet_rows()
    for returned in csv_data:
        identity = returned["answer_id"]
        original = originals.get(identity)
        if original is None or identity in seen or None in returned or any(value is None for value in returned.values()):
            raise ValueError(f"Unknown, duplicate or malformed packet row {identity}")
        seen.add(identity)
        if identity not in rubrics or not rubric_matches(original, rubrics[identity]):
            raise ValueError(f"Archived rubric does not match rubrics-v1 for {identity}")
        for key in TEXT_FIELDS.intersection(fields):
            if decode_cell(returned[key]) != str(original[key]):
                raise ValueError(f"Packet rubric or answer field changed for {identity}: {key}")
        if exposure == "none" and original.get("review_mode", "blind") != "blind":
            raise ValueError("An assisted packet cannot support a blind return")
        if "answer_version" in returned and original["answer_version"] != text_hash({"learner_answer": original["learner_answer"]}):
            raise ValueError(f"Archived answer hash mismatch: {identity}")


def parse_return(data, raw, digest, reviewer, exposure, vault):
    fields = data["header"]
    with tempfile.TemporaryDirectory(dir=vault) as folder:
        snapshot = Path(folder) / "review.csv"
        compatible = Path(folder) / "reviews.jsonl"
        snapshot.write_bytes(raw)
        # All supported historical packets use the current scoring columns.
        if exposure != "none" and "review_mode" in fields:
            with snapshot.open(encoding="utf-8-sig", newline="") as stream:
                adapted = list(csv.DictReader(stream))
            with snapshot.open("w", encoding="utf8", newline="") as stream:
                writer = csv.DictWriter(stream, fields)
                writer.writeheader()
                writer.writerows(dict(row, review_mode="assisted") for row in adapted)
        intake(snapshot, reviewer, "blind" if exposure == "none" else "assisted", compatible)
        return [dict(json.loads(line), original_csv_sha256=digest, exposure=exposure, rubric="rubrics-v1")
                for line in compatible.read_text(encoding="utf8").splitlines()]


def status(plan, vault):
    universe = candidates()
    observed = {}
    conflicts = []
    excluded = Counter()
    for path in sorted(vault.glob("*/reviews.jsonl")):
        receipt = load_json(path.with_name("receipt.json"))
        if (receipt["status"] != "accepted" or path.parent.name != f'{receipt["reviewer"]}-{receipt["csv_sha256"]}'
                or sha256(path.with_name("submission.csv").read_bytes()).hexdigest() != receipt["csv_sha256"]):
            raise ValueError(f"Invalid preserved submission: {path.parent.name}")
        for line in path.read_text(encoding="utf8").splitlines():
            row = json.loads(line)
            key = row["answer_id"], row["reviewer"]
            pair = plan.get(key[0], {})
            if key[1] not in (pair.get("primary"), pair.get("secondary")):
                excluded["outside_consolidated_assignment"] += 1
                continue
            if (row["mode"] != "blind" or row["exposure"] != "none"
                    or row["rubric"] != "rubrics-v1" or not (row.get("evidence") or "").strip()):
                excluded["exposed_or_incomplete"] += 1
                continue
            if row["answer_sha256"] != text_hash(universe[key[0]]):
                excluded["answer_text_mismatch"] += 1
                continue
            if key in observed:
                conflicts.append({"answer_id": key[0], "reviewer": key[1],
                                  "returns": [observed[key]["original_csv_sha256"], row["original_csv_sha256"]]})
            else:
                observed[key] = row
    for item in conflicts:
        observed.pop((item["answer_id"], item["reviewer"]), None)
    missing = {name: [i for i, pair in sorted(plan.items())
                      if name in (pair["primary"], pair["secondary"]) and (i, name) not in observed]
               for name in REVIEWERS}
    return observed, {"blind_eligible": len(observed), "missing": missing, "duplicates": conflicts,
                      "exclusions": dict(excluded)}


def report(plan_path, vault, output, approved=None):
    plan = load_json(plan_path)
    observed, result = status(plan, vault)
    approved_rows = {}
    if approved:
        for line in approved.read_text(encoding="utf8").splitlines():
            row = json.loads(line)
            identity = row["answer_id"]
            if (identity not in plan or identity in approved_rows or not row.get("adjudicated")
                    or (row.get("gold") or {}).get("source") != "adjudicated-blind-human"
                    or not row.get("adjudication")):
                raise ValueError(f"Invalid frozen approval: {identity}")
            approved_rows[identity] = row["adjudication"]
    output.mkdir(parents=True, exist_ok=False)
    decisions = output / "eligible-private.jsonl"
    decisions.write_text("".join(json.dumps(row) + "\n" for row in observed.values()), encoding="utf8")
    result["agreement"] = agreement(plan_path, [decisions])
    result["adjudication_queue"] = [item for pair in result["agreement"]["per_pair"] for item in pair["disagreements"]]
    eligible_ids = {identity for identity, _ in observed}
    result["approved_references"] = len(approved_rows)
    result["adjudication_status"] = {identity: ("approved" if identity in approved_rows
                                               else "awaiting_adjudication"
                                               if all((identity, reviewer) in observed
                                                      for reviewer in (pair["primary"], pair["secondary"]) if reviewer)
                                               else "awaiting_reviews")
                                      for identity, pair in plan.items()
                                      if identity in eligible_ids or identity in approved_rows}
    if approved:
        result["approved_file_sha256"] = sha256(approved.read_bytes()).hexdigest()
    (output / "status.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    return {k: len(v) for k, v in result["missing"].items()}


def freeze(plan_path, vault, approvals, destination):
    plan = load_json(plan_path)
    observed, _ = status(plan, vault)
    questions, labels, _ = catalog.load_catalog()
    skills = grader_prompt.load_skills()
    pool = candidates()
    frozen = {}
    for decision in load_json(approvals):
        identity = decision["answer_id"]
        row = pool[identity]
        pair = plan[identity]
        required = [person for person in (pair["primary"], pair["secondary"]) if person]
        approved_by = decision["adjudicator"].strip()
        if (identity in frozen or decision["status"] != "approved" or not decision["rationale"].strip()
                or approved_by not in REVIEWERS or approved_by in required or decision["rubric"] != "rubrics-v1"
                or decision["answer_sha256"] != text_hash(row) or not all((identity, person) in observed for person in required)):
            raise ValueError(f"No complete independent adjudication for {identity}")
        date.fromisoformat(decision["approved_on"])
        if decision["review_csv_sha256"] != {person: observed[(identity, person)]["original_csv_sha256"] for person in required}:
            raise ValueError(f"Approval sources do not match accepted reviews for {identity}")
        gold = decision["gold"]
        question = questions[row["question_id"]]
        coverage = gold["concept_coverage"]
        cap = gold["cap"]
        if (not isinstance(coverage, list) or grader_prompt.validate_evaluation(gold, question, skills, labels)
                or len(coverage) != len(question["expected_concepts"])
                or set(coverage) - set(catalog.COVERAGE_STATUSES)
                or cap not in ("none", "core misconception", "other incorrect claim")
                or (cap == "core misconception") != bool(gold["misconceptions"])
                or gold["correctness"] != rubric_score(coverage, cap)):
            raise ValueError(f"Approved grade fails rubric checks: {identity}")
        frozen[identity] = dict(row, adjudicated=True, gold=dict(gold, source="adjudicated-blind-human"),
                                labels=[dict(observed[(identity, person)], annotator=person) for person in required],
                                adjudication={key: value for key, value in decision.items() if key != "gold"})
    if not frozen:
        raise ValueError("No explicit approval decisions supplied")
    with destination.open("x", encoding="utf8", newline="\n") as stream:
        for row in frozen.values():
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"frozen": len(frozen), "sha256": sha256(destination.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action, paths in (("intake", ("source", "packet", "vault")), ("status", ("plan", "vault", "output")),
                          ("freeze", ("plan", "vault", "approvals", "destination"))):
        command = sub.add_parser(action)
        for name in paths:
            command.add_argument(name, type=Path)
        if action == "status":
            command.add_argument("--approved", type=Path)
        if action == "intake":
            command.add_argument("--reviewer", choices=REVIEWERS, required=True)
            command.add_argument("--exposure", choices=("none", "ai", "peer", "both", "unknown"), required=True)
    a = parser.parse_args()
    if a.action == "intake":
        result = archive_return(a.source, a.packet, a.reviewer, a.exposure, a.vault)
    elif a.action == "status":
        result = report(a.plan, a.vault, a.output, a.approved)
    else:
        result = freeze(a.plan, a.vault, a.approvals, a.destination)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
