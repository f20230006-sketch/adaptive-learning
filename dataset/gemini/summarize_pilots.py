"""Build a provider-comparison summary from the archived development evidence."""
import argparse
from collections import Counter
import json
from pathlib import Path
import statistics

from annotate_gemini import read_events, read_json, write_json
from audit_run import disagreement


def main(root, out):
    audit = read_json(root / "derived/quality-audit.json")
    pairs = read_json(root / "derived/disagreements.json")
    gemini = read_events(root / "raw/flash-lite/events.jsonl")
    local = read_events(root / "raw/local-gemma/events.jsonl")
    openai = read_events(root / "raw/openai-nano-one-case.jsonl")
    original = read_events(root / "raw/flash-38/events.jsonl")
    first = {e["answer_id"]: e["annotation"] for e in gemini if e["role"] == "first" and e["event"] == "validated"}
    local_grades = {e["answer_id"]: e["annotation"] for e in local if e["event"] == "validated"}
    matched = sorted(first.keys() & local_grades.keys())
    oa = next((e for e in openai if e["event"] != "request"), {})
    oa_aid = oa.get("answer_id")
    scores = lambda annotations: {key: value["correctness"] for key, value in annotations.items()}
    result = {
        "gemini": {"development_cases": audit["selected_cases"], "requests_new": audit["events"]["request"],
                   "reused": audit["reused_provider_outcomes"], "accepted": audit["events"]["validated"],
                   "rejected": audit["events"]["rejected"], "pairs": len(pairs),
                   "pairs_with_disagreement": sum(bool(p["fields"]) for p in pairs),
                   "disagreements_by_field": audit["disagreements_by_field"],
                   "tokens_new": audit["token_usage"],
                   "median_seconds": {role: statistics.median(e["elapsed_seconds"] for e in gemini
                                                              if e["role"] == role and e["event"] in {"validated", "rejected"})
                                      for role in ("first", "second")},
                   "demand_errors_38_flash": sum(e.get("status") == 503 for e in original)},
        "local": {"model": "gemma4:26b", "accepted": len(local_grades), "matched_candidates": len(matched),
                  "matched_score_disagreements": {i: {"flash_lite": first[i]["correctness"],
                                                     "gemma": local_grades[i]["correctness"]}
                                                  for i in matched if "correctness" in disagreement(first[i], local_grades[i])},
                  "scores": scores(local_grades),
                  "median_successful_seconds": statistics.median(e["elapsed_seconds"] for e in local
                                                                  if e["event"] == "validated")},
        "openai": {"requests": sum(e["event"] == "request" for e in openai), "model": oa.get("model_served"),
                   "accepted": "annotation" in oa, "elapsed_seconds": oa.get("elapsed_seconds"),
                   "estimated_standard_usd": oa.get("estimated_standard_usd"),
                   "response": oa.get("annotation"),
                   "same_case_gemini": first.get(oa_aid), "same_case_gemma": local_grades.get(oa_aid)},
        "independent_human_references": audit["adjudicated_blind_references"],
    }
    write_json(out, result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("evidence", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    main(a.evidence, a.output)
