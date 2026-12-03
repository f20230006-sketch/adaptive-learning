"""Create coverage-aware agreement, audit, and review queues for the fixed 17 cases."""
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
from random import Random
import statistics

from annotation import SCHEMA, calibration, catalog, corpus, payload, strict_json, validated, validate_shape
from annotate_gemini import read_events, write_json
from audit_run import approved_references, signatures
from local_training_question_pilot import HERE, pilot_cases

FIELDS = ("correctness", "concept", "misconceptions", "factual_errors", "evidence", "ambiguity")
RICH = ("flash_primary", "flash_verifier", "nano", "gemma")


def annotation(row, item):
    value = row.get("annotation")
    if not value:
        return None
    checked = validated({k: v for k, v in value.items() if k not in {"correctness", "cap"}}, item)
    if checked != value:
        raise ValueError("Provider annotation changed since validation")
    return checked


def by_case(events, key="answer_id"):
    return {e[key]: e for e in events if e.get("event") != "request"}


def successes(events):
    return {k: e for k, e in events.items() if e.get("annotation")}


def discrepancy(left, right):
    compared = {}
    shared = sorted(left.keys() & right.keys())
    for field in FIELDS:
        pairs = [(left[aid][field], right[aid][field]) for aid in shared if field in left[aid] and field in right[aid]]
        compared[field] = {"n": len(pairs), "exact": sum(a == b for a, b in pairs)} if pairs else None
    score_errors = [abs(left[aid]["correctness"] - right[aid]["correctness"]) for aid in shared]
    return {"shared": len(shared), "fields": compared,
            "mean_absolute_score_difference": statistics.mean(score_errors) if score_errors else None}


def reference_metrics(predictions, refs, rows, bootstrap=1000):
    selected = sorted(predictions.keys() & refs.keys())
    if not selected:
        return None
    pairs = [(predictions[aid], refs[aid]) for aid in selected]
    scores = [abs(a["correctness"] - b["correctness"]) for a, b in pairs]
    concepts = [(a, b) for p, r in pairs if "concept" in p
                for a, b in zip(p["concept"], r["concept"], strict=True)]
    tp = sum(len(p["misconceptions"] & r["misconceptions"]) for p, r in pairs)
    fp = sum(len(p["misconceptions"] - r["misconceptions"]) for p, r in pairs)
    fn = sum(len(r["misconceptions"] - p["misconceptions"]) for p, r in pairs)
    # The case remains the reported unit. Cluster by question for a descriptive MAE interval.
    group = {}
    for aid, error in zip(selected, scores, strict=True):
        group.setdefault(rows[aid]["question_id"], []).append(error)
    rng = Random(1782)
    distribution = []
    if len(group) >= 2:
        buckets = list(group.values())
        distribution = sorted(statistics.mean(e for bucket in rng.choices(buckets, k=len(buckets)) for e in bucket)
                              for _ in range(bootstrap))
    return {"accepted_reference_pairs": len(selected), "reference_count": len(refs),
            "acceptance_coverage": len(selected)/len(refs), "questions": len(group),
            "mae": statistics.mean(scores),
            "cluster_bootstrap_mae_95": [distribution[24], distribution[974]] if distribution else None,
            "concept_count": len(concepts),
            "concept_agreement": sum(a == b for a, b in concepts) / len(concepts) if concepts else None,
            "misconception_precision": tp/(tp+fp) if tp+fp else None,
            "misconception_recall": tp/(tp+fn) if tp+fn else None,
            "misconception_f1": 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
            "adversarial_pairs": sum(rows[i]["category"] == "adversarial" for i in selected),
            "inflated_adversarial_scores": [i for i in selected if rows[i]["category"] == "adversarial"
                                           and predictions[i]["correctness"] > refs[i]["correctness"]],
            "evidence_semantic_quality": None}


def timing(items, sources, accepted):
    latencies = [e["elapsed_seconds"] for e in items.values() if "elapsed_seconds" in e]
    return {"cases_attempted": len(items), "accepted": len(accepted),
            "valued_latency_cases": len(latencies),
            "median_elapsed_seconds": round(statistics.median(latencies), 3) if latencies else None,
            "new_request_events": sum(e.get("event") == "request" for e in sources),
            "reused_annotations": sum(bool(e.get("reused")) for e in items.values()),
            "final_failures": {aid: e.get("validation_error") or e.get("reason") or e.get("error_type")
                               for aid, e in items.items() if aid not in accepted}}


def output_structure(entry):
    raw = entry.get("response_text", "")
    try:
        decoded = strict_json(raw)
    except ValueError:
        return False, False
    try:
        validate_shape(decoded, SCHEMA)
    except ValueError:
        return True, False
    return True, True


def advisory_pair(a, b):
    return bool(a and b and not a["human_review"] and not b["human_review"]
                and all(signatures(a)[f] == signatures(b)[f] for f in FIELDS if f != "evidence"))


def local_pilot(root, output):
    source = root / "raw/local-new-questions/events.jsonl"
    cases = {a["answer_id"]: a for a in pilot_cases(HERE / "new_question_pilot.json")}
    events = read_events(source)
    latest = by_case(events)
    grades = {aid: annotation(e, cases[aid]) for aid, e in successes(latest).items()}
    if set(latest) - cases.keys():
        raise ValueError("Out-of-corpus training pilot outcome")
    import json
    with (output / "local-training-silver.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for aid, value in sorted(grades.items()):
            stream.write(json.dumps({"answer_id": aid, "split": "train-pilot",
                                     "provenance": "local-gemma-model-suggestion",
                                     "training_eligible": False, "annotation": value}, ensure_ascii=False) + "\n")
    write_json(output / "local-pilot-audit.json", {"planned_cases": len(cases), "accepted": len(grades),
        "training_eligible": 0, "errors": {aid: e.get("reason") or e.get("error_type")
                                          for aid, e in latest.items() if aid not in grades},
        "score_distribution": dict(Counter(a["correctness"] for a in grades.values())),
        "patterns": dict(Counter("/".join(signatures(a)["concept"]) for a in grades.values())),
        "misconception_frequency": dict(Counter(m["id"] for a in grades.values() for m in a["misconceptions"])),
        "unlabelled_misconception_arrays": sum(not a["misconceptions"] for a in grades.values())})


def main(root, output, references):
    rows = corpus()
    ids = calibration(rows)
    questions, labels, _ = catalog.load_catalog()
    items = {aid: payload(rows[aid], questions, labels) for aid in ids}
    flash = read_events(root / "raw/flash-lite/events.jsonl")
    sources = {"flash_primary": [r for r in flash if r["role"] == "first"],
               "flash_verifier": [r for r in flash if r["role"] == "second"],
               "nano": read_events(root / "raw/nano/events.jsonl"),
               "gemma": read_events(root / "raw/gemma/events.jsonl")}
    latest = {name: by_case(events) for name, events in sources.items()}
    for records in latest.values():
        if set(records) - set(ids):
            raise ValueError("Off-sample annotation")
    grades = {name: {aid: annotation(e, items[aid]) for aid, e in successes(records).items()}
              for name, records in latest.items()}
    normalized = {name: {aid: signatures(grade) for aid, grade in records.items()} for name, records in grades.items()}
    qwen_raw = read_events(root / "raw/qwen-original.jsonl")
    qwen = {}
    for e in qwen_raw:
        aid = e["reference"]["id"]
        assert aid in items and e["style"] == "original" and e["reference"]["answer"] == items[aid]["candidate_answer"]
        qwen[aid] = {**e, "elapsed_seconds": e["elapsed_ms"] / 1000, "error_type": e.get("error"),
                     "annotation": e.get("prediction")}
    normalized["qwen_original"] = {aid: {"correctness": e["prediction"]["correctness"],
                                         "misconceptions": set(e["prediction"]["misconceptions"])}
                                  for aid, e in qwen.items() if "prediction" in e}
    summaries = {name: timing(latest[name], sources[name], normalized[name]) for name in RICH}
    summaries["qwen_original"] = timing(qwen, [], normalized["qwen_original"])
    summaries["qwen_original"]["new_request_events"] = sum(len(e["attempts"]) for e in qwen_raw)
    for name, outcomes in normalized.items():
        if name in RICH:
            shapes = [output_structure(e) for e in latest[name].values()]
            summaries[name]["json_parseable_cases"] = sum(parseable for parseable, _ in shapes)
            summaries[name]["structured_cases"] = sum(shaped for _, shaped in shapes)
            summaries[name]["quote_validated_cases"] = len(outcomes)
            summaries[name]["factual_error_cases"] = sum(bool(a["factual_errors"]) for a in outcomes.values())
            summaries[name]["ambiguity_flagged_cases"] = sum(bool(a["ambiguity"]) for a in outcomes.values())
        else:
            summaries[name]["json_parseable_cases"] = sum(any(t.get("validJsonObject") for t in e["attempts"])
                                                          for e in qwen.values())
            summaries[name]["structured_cases"] = sum(any(t.get("validSchema") for t in e["attempts"])
                                                       for e in qwen.values())
            summaries[name]["quote_validated_cases"] = None
        summaries[name]["score_distribution"] = dict(Counter(a["correctness"] for a in outcomes.values()))
        summaries[name]["predicted_misconceptions"] = dict(Counter(m for a in outcomes.values()
                                                                   for m in sorted(a["misconceptions"])))
        summaries[name]["draft_misconception_without_label"] = sum(
            rows[aid]["category"] == "misconception" and not a["misconceptions"] for aid, a in outcomes.items())
        summaries[name]["concept_pattern_frequency"] = dict(Counter(
            "/".join(a["concept"]) for a in outcomes.values() if "concept" in a)) if name in RICH else None
        summaries[name]["adversarial_scores"] = {aid: outcomes[aid]["correctness"] for aid in ids
                                                  if aid in outcomes and rows[aid]["category"] == "adversarial"}
        summaries[name]["policy_abstentions"] = sum(a["human_review"] or bool(a["ambiguity_flags"])
                                                    for a in grades[name].values()) if name in RICH else None
    nano = sources["nano"]
    summaries["nano"]["statuses"] = dict(Counter(e.get("status", e["event"]) for e in nano if e["event"] != "request"))
    summaries["nano"]["additional_estimated_cost_usd"] = sum(e.get("estimated_cost_nano_usd") or 0 for e in nano)/1e9
    summaries["nano"]["usage_new"] = {field: sum(e.get("usage", {}).get(field, 0) for e in nano if not e.get("reused"))
                                     for field in ("input_tokens", "output_tokens")}
    summaries["nano"]["reserved_additional_usd"] = sum(e.get("reservation_nano_usd", 0) for e in nano
                                                       if e["event"] == "request")/1e9
    for name in ("flash_primary", "flash_verifier"):
        summaries[name]["usage_including_reused"] = {
            field: sum(e.get("provider_response", {}).get("usage_metadata", {}).get(field, 0) for e in sources[name])
            for field in ("prompt_token_count", "candidates_token_count", "total_token_count")}
    summaries["gemma"]["usage_including_reused"] = {
        field: sum(e.get("provider_response", {}).get(field, 0) for e in sources["gemma"])
        for field in ("prompt_eval_count", "eval_count")}
    summaries["qwen_original"]["usage"] = {
        field: sum((t.get("usage") or {}).get(field, 0) for e in qwen_raw for t in e["attempts"])
        for field in ("prompt_tokens", "completion_tokens", "total_tokens")}
    refs = approved_references(references, ids, questions, labels, rows)
    pairwise = {f"{a} / {b}": discrepancy(normalized[a], normalized[b])
                for a, b in combinations(normalized, 2)}
    policy_pairs = [("flash_primary","flash_verifier"),("flash_primary","nano"),("gemma","flash_primary")]
    policies = {f"{a} + {b}": sum(advisory_pair(grades[a].get(i), grades[b].get(i)) for i in ids) for a,b in policy_pairs}
    queue = []
    residual = []
    for i in ids:
        score_values = {n: a[i]["correctness"] for n, a in normalized.items() if i in a}
        labels_seen = {n: sorted(a[i]["misconceptions"]) for n, a in normalized.items() if i in a}
        flags = []
        if len(set(score_values.values())) > 1:
            flags.append("score disagreement")
        if len({tuple(a) for a in labels_seen.values()}) > 1:
            flags.append("misconception disagreement")
        rich = [values[i] for name, values in normalized.items() if name in RICH and i in values]
        if len({a["concept"] for a in rich}) > 1:
            flags.append("concept disagreement")
        if len({frozenset(a["factual_errors"]) for a in rich}) > 1:
            flags.append("factual-error disagreement")
        if rich and any(a["evidence"] != rich[0]["evidence"] for a in rich[1:]):
            flags.append("evidence span disagreement")
        if len({frozenset(a["ambiguity"]) for a in rich}) > 1 or any(a["ambiguity"] for a in rich):
            flags.append("ambiguity")
        if any(i not in a for a in normalized.values()):
            flags.append("rejection or missing outcome")
        if any(i in record and record[i]["human_review"] for record in grades.values()):
            flags.append("AI review recommendation")
        if rows[i]["category"] == "adversarial":
            flags.append("adversarial answer")
        if rows[i]["category"] == "misconception" and any(not a for a in labels_seen.values()):
            flags.append("possible label omission")
        priority = sum(3 if flag in ("score disagreement","misconception disagreement","rejection or missing outcome")
                       else 1 for flag in flags)
        queue.append({"answer_id": i, "scores": score_values, "misconceptions": labels_seen,
                      "flags": flags, "priority": priority})
        if not flags:
            residual.append(i)
    audit_ids = set(Random(1782).sample(residual, (len(residual) + 4)//5))
    for entry in queue:
        if entry["answer_id"] in audit_ids:
            entry["flags"].append("random audit of low-disagreement cases")
            entry["priority"] = 1
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "matched-summary.json", {"selected_cases": len(ids), "provider_models": summaries,
        "pairwise": pairwise, "provisional_policy_coverage": policies, "human_references": len(refs),
        "reference_metrics": {n: reference_metrics(a, refs, rows) for n, a in normalized.items()}})
    write_json(output / "coordinator-review-queue.json", sorted(queue, key=lambda a:(-a["priority"], a["answer_id"])))
    local_pilot(root, output)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("evidence", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--references", type=Path)
    a = p.parse_args()
    main(a.evidence, a.output, a.references)
