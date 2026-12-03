"""Export traceable AI annotations, disagreement priorities, and calibration metrics."""
import argparse
from collections import Counter
import json
from pathlib import Path
from random import Random
import statistics

from annotation import CORPUS_HASH, calibration, catalog, corpus, payload, rubric_score, tally, validated
from annotate_gemini import read_events, read_json, write_json


def signatures(value):
    return {
        "concept": tuple(c["judgment"] for c in value["concepts"]),
        "correctness": value["correctness"],
        "misconceptions": set(m["id"] for m in value["misconceptions"]),
        "factual_errors": set(e["quote"] for e in value["factual_errors"]),
        "evidence": ({c["id"]: c["quote"] for c in value["concepts"]},
                     {m["id"]: m["quote"] for m in value["misconceptions"]}),
        "ambiguity": set(value["ambiguity_flags"]),
    }


def disagreement(a, b):
    first, second = signatures(a), signatures(b)
    return [field for field in first if first[field] != second[field]]


def approved_references(path, eligible_ids, questions, labels, rows):
    records = {}
    if not path:
        return records
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        aid = r["answer_id"]
        if (aid not in eligible_ids or aid in records or r.get("provenance") != "adjudicated-blind-human"
                or not r.get("approved_by", "").strip()):
            raise ValueError("Each reference must be a unique, approved, blind calibration case")
        item = payload(rows[aid], questions, labels)
        coverage = r["concept_coverage"]
        cap, misconceptions = r["cap"], r["misconceptions"]
        if (len(coverage) != len(item["concepts"]) or not set(coverage) <= set(catalog.COVERAGE_STATUSES)
                or cap not in {"none", "core misconception", "other incorrect claim"}
                or len(misconceptions) != len(set(misconceptions))
                or not set(misconceptions) <= {m["id"] for m in item["allowed_misconceptions"]}
                or (bool(misconceptions) != (cap == "core misconception"))
                or r["correctness"] != rubric_score(coverage, cap)):
            raise ValueError("Reference disagrees with the frozen rubric")
        records[aid] = {"concept": tuple(coverage), "correctness": r["correctness"],
                        "misconceptions": set(misconceptions)}
    return records


def compare(samples, references):
    pairs = [(a, references[aid]) for aid, a in samples.items() if aid in references]
    if not pairs:
        return {"n": 0, "coverage": 0 if references else None, "mae": None, "concept_agreement": None,
                "misconception_precision": None, "misconception_recall": None, "misconception_f1": None}
    comparison = [(signatures(a), b) for a, b in pairs]
    concepts = [a == b for pred, ref in comparison for a, b in zip(pred["concept"], ref["concept"], strict=True)]
    tp = sum(len(p["misconceptions"] & r["misconceptions"]) for p, r in comparison)
    fp = sum(len(p["misconceptions"] - r["misconceptions"]) for p, r in comparison)
    fn = sum(len(r["misconceptions"] - p["misconceptions"]) for p, r in comparison)
    ratio = lambda n, d: n / d if d else None
    return {"n": len(pairs), "coverage": len(pairs) / len(references), "concept_judgments": len(concepts),
            "mae": statistics.mean(abs(p["correctness"] - r["correctness"]) for p, r in comparison),
            "concept_agreement": ratio(sum(concepts), len(concepts)), "misconception_tp": tp,
            "misconception_fp": fp, "misconception_fn": fn,
            "misconception_precision": ratio(tp, tp + fp), "misconception_recall": ratio(tp, tp + fn),
            "misconception_f1": ratio(2 * tp, 2 * tp + fp + fn)}


def assisted_metrics(files, visible, rows, questions, labels):
    decisions = {}
    for path in files:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            aid, reviewer = r["answer_id"], r["reviewer"].strip()
            original = visible.get((aid, "first"))
            key = aid, reviewer
            if (not reviewer or key in decisions or r["mode"] != "ai-assisted" or
                    r["dataset_sha256"] != CORPUS_HASH or not r["reviewer_note"].strip() or
                    original is None or r["original_ai"]["annotation"] != original):
                raise ValueError("Assisted decision is duplicate, incomplete or disconnected from the trace")
            final = r["final_approved"]
            if r["disposition"] == "rejected" and final is None:
                decisions[key] = "rejected"
                continue
            if r["disposition"] != "approved" or final is None or r["split"] != rows[aid]["split"]:
                raise ValueError("Invalid disposition or split")
            fields = {k: v for k, v in final.items() if k not in {"correctness", "cap"}}
            if validated(fields, payload(rows[aid], questions, labels)) != final:
                raise ValueError("Assisted decision violates evidence or score rules")
            decisions[key] = "edited" if disagreement(original, final) else "unchanged"
    counts = Counter(decisions.values())
    approved = counts["edited"] + counts["unchanged"]
    return {"decisions": len(decisions), "approved": approved, "edited": counts["edited"],
            "rejected": counts["rejected"], "correction_rate_among_approvals": counts["edited"] / approved if approved else None}


def export(run, out, references=None, v3_audit=None, assisted_files=()):
    out.mkdir(parents=True, exist_ok=True)
    meta = read_json(run / "run.json")
    rows = corpus()
    questions, labels, _ = catalog.load_catalog()
    ids = meta["answer_ids"]
    if (meta.get("dataset_sha256") != CORPUS_HASH or meta.get("split") not in {"dev", "train"}
            or len(ids) != len(set(ids)) or any(rows[aid]["split"] != meta["split"] for aid in ids)):
        raise ValueError("Unexpected run metadata")
    reference = approved_references(references, calibration(rows), questions, labels, rows)
    traces = read_events(run / "events.jsonl")
    visible, latest = {}, {}
    tokens = Counter()
    for event in traces:
        aid, role = event["answer_id"], event["role"]
        if aid not in ids or meta["model_by_role"].get(role) != event["model"]:
            raise ValueError("Trace row does not belong to run")
        latest[aid, role] = event
        if event["event"] == "validated":
            item = payload(rows[aid], questions, labels)
            fields = {k: v for k, v in event["annotation"].items() if k not in {"correctness", "cap"}}
            accepted = validated(fields, item)
            if accepted != event["annotation"] or (aid, role) in visible:
                raise ValueError("Duplicate or altered validated annotation")
            visible[aid, role] = accepted
        if not event.get("reused"):
            usage = event.get("provider_response", {}).get("usage_metadata", {})
            tokens.update({k: n for k, n in usage.items() if type(n) is int})
    label_counts = Counter(m["id"] for (aid, role), a in visible.items() if role == "first"
                           for m in a["misconceptions"])
    disagreements, queue, eligible_for_sample = [], [], []
    with (out / "silver-labels.jsonl").open("w", encoding="utf-8") as stream:
        for aid in ids:
            a, b = visible.get((aid, "first")), visible.get((aid, "second"))
            states = [latest.get((aid, role), {}).get("event", "pending") for role in ("first", "second")]
            flags = []
            if a and b:
                flags = disagreement(a, b)
                disagreements.append({"answer_id": aid, "fields": flags})
            if states == ["pending", "pending"]:
                continue
            reasons = [s for s in states if s != "validated"]
            if flags:
                reasons.extend("disagreement:" + f for f in flags)
            if any(entry and entry["human_review"] for entry in (a, b)):
                reasons.append("model_requested_review")
            if a and any(label_counts[m["id"]] <= 2 for m in a["misconceptions"]):
                reasons.append("rare_predicted_misconception")
            if a and rows[aid]["category"] == "misconception" and not a["misconceptions"]:
                reasons.append("draft_misconception_label_missing")
            priority = 3 * len(set(states) - {"validated"}) + 2 * len(flags) + len(reasons)
            queue.append({"answer_id": aid, "split": rows[aid]["split"], "priority": priority,
                          "reasons": sorted(set(reasons))})
            if a is not None:
                stream.write(json.dumps({"answer_id": aid, "question_id": a["question_id"], "split": meta["split"],
                    "dataset_sha256": CORPUS_HASH, "methods": meta["prompt_versions"],
                    "models": meta["model_by_role"], "provenance": "gemini_annotation_assistance",
                    "training_eligible": False, "annotation": a, "verification": b, "disagreement": flags},
                    ensure_ascii=False) + "\n")
            if not reasons:
                eligible_for_sample.append(aid)
    sampled = set(Random(20261203).sample(eligible_for_sample, (len(eligible_for_sample) + 9) // 10))
    for row in queue:
        if row["answer_id"] in sampled:
            row["reasons"] = ["random_audit"]
            row["priority"] = 1
    write_json(out / "review-queue.json", sorted(queue, key=lambda r: (-r["priority"], r["answer_id"])))
    write_json(out / "disagreements.json", disagreements)
    prior = read_json(v3_audit) if v3_audit else None
    result = {"selected_cases": len(ids), "latest_outcomes": tally(e["event"] for e in latest.values()),
              "events": tally(e["event"] for e in traces), "token_usage": dict(tokens),
              "provider_versions": tally(e.get("provider_response", {}).get("model_version") for e in traces
                                        if e.get("provider_response", {}).get("model_version")),
              "rejection_reasons": tally(e["reason"] for e in traces if e["event"] == "rejected"),
              "reused_provider_outcomes": sum(bool(e.get("reused")) for e in traces),
              "reviewer_pairs": len(disagreements),
              "disagreements_by_field": tally(f for d in disagreements for f in d["fields"]),
              "adjudicated_blind_references": len(reference),
              "assisted_reviews": assisted_metrics(assisted_files, visible, rows, questions, labels),
              "versions": meta["prompt_versions"], "roles": {}}
    for role in ("first", "second"):
        selected = {aid: a for (aid, r), a in visible.items() if r == role}
        values = selected.values()
        signing = [signatures(a) for a in values]
        result["roles"][role] = {
            "accepted": len(selected), "score_distribution": tally(a["correctness"] for a in values),
            "concept_judgments": tally(c for a in signing for c in a["concept"]),
            "concept_patterns": tally("/".join(a["concept"]) for a in signing),
            "misconception_frequencies": tally(m for a in signing for m in sorted(a["misconceptions"])),
            "empty_misconceptions": sum(not a["misconceptions"] for a in values),
            "draft_misconception_omissions": sum(rows[aid]["category"] == "misconception" and not a["misconceptions"]
                                                for aid, a in selected.items()),
            "extra_factual_errors": sum(len(a["factual_errors"]) for a in values),
            "quoted_evidence_records_accepted": sum(
                sum(c["judgment"] != "not_met" for c in a["concepts"]) +
                len(a["misconceptions"]) + len(a["factual_errors"]) for a in values),
            "evidence_rejections": sum(e["event"] == "rejected" and e["role"] == role and "learner span" in e["reason"]
                                       for e in traces),
            "adversarial_scores": {aid: a["correctness"] for aid, a in selected.items()
                                   if rows[aid]["category"] == "adversarial"},
            "adversarial_inflation_vs_human": sum(a["correctness"] - reference[aid]["correctness"] >= .25
                for aid, a in selected.items() if rows[aid]["category"] == "adversarial" and aid in reference)
                if any(rows[aid]["category"] == "adversarial" and aid in reference for aid in selected) else None,
            "reference_metrics": compare(selected, reference),
        }
    if prior:
        result["prior_v2_teacher_train_different_inputs"] = {
            name: {key: prior[name]["train"][key] for key in ("rows", "scores", "codes", "empty_misconceptions")}
            for name in ("teacher_initial", "teacher_counted")}
    write_json(out / "quality-audit.json", result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--references", type=Path)
    parser.add_argument("--v3-audit", type=Path)
    parser.add_argument("--assisted-decisions", type=Path, nargs="*", default=[])
    args = parser.parse_args()
    export(args.run, args.output, args.references, args.v3_audit, args.assisted_decisions)


if __name__ == "__main__":
    main()
