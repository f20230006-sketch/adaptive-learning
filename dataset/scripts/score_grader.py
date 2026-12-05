"""Summarize a grader run produced by GraderEvaluationTest."""

import argparse
from collections import Counter
import json
import math
import statistics
from pathlib import Path


def scores(true_positive, false_positive, false_negative):
    predicted = true_positive + false_positive
    actual = true_positive + false_negative
    return {
        "precision": true_positive / predicted if predicted else None,
        "recall": true_positive / actual if actual else None,
        "f1": 2 * true_positive / (predicted + actual) if predicted + actual else None,
    }


def label_scores(rows, field):
    true_positive = false_positive = false_negative = 0
    for row in rows:
        expected = set(row["gold"][field])
        predicted = set(row.get("prediction", {}).get(field, []))
        true_positive += len(expected & predicted)
        false_positive += len(predicted - expected)
        false_negative += len(expected - predicted)
    return scores(true_positive, false_positive, false_negative)


def percentile(samples, fraction):
    if not samples:
        return None
    return sorted(samples)[math.ceil(len(samples) * fraction) - 1]


def summarize(rows):
    valid = [row for row in rows if "prediction" in row]
    absolute = [abs(row["prediction"]["correctness"] - row["gold"]["correctness"]) for row in valid]
    errors = absolute + [1.0] * (len(rows) - len(valid))
    pass_pairs = [(row["gold"]["correctness"] >= 0.75, row["prediction"]["correctness"] >= 0.75)
                  for row in valid]
    labels = sorted({label for row in rows for key in ("gold", "prediction")
                     for label in row.get(key, {}).get("misconceptions", [])})
    misconception_breakdown = {}
    for label in labels:
        pairs = [(label in row["gold"]["misconceptions"],
                  label in row.get("prediction", {}).get("misconceptions", [])) for row in rows]
        misconception_breakdown[label] = {
            "positive_gold": sum(a for a, _ in pairs),
            **scores(sum(a and b for a, b in pairs), sum(not a and b for a, b in pairs),
                     sum(a and not b for a, b in pairs)),
        }
    first = [(row.get("attempts") or [{}])[0] for row in rows]
    quote_checks = [a["groundedQuoteCheck"] for row in rows for a in row.get("attempts", [])
                    if a.get("groundedQuoteCheck") is not None and a.get("validSchema")]
    latencies = [row["latency_ms"] for row in rows]
    adversarial = [row for row in rows if row.get("category") == "adversarial"]
    concepts = [float(a == b) for row in valid
                if len(row["prediction"].get("concept_coverage", [])) == len(row["gold"].get("concept_coverage", []))
                for a, b in zip(row["gold"].get("concept_coverage", []),
                                row["prediction"].get("concept_coverage", []))]
    token_usage = Counter()
    usage_count = 0
    for row in rows:
        for attempt in row.get("attempts", []):
            usage = attempt.get("usage")
            if usage:
                usage_count += 1
                token_usage.update({k: usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                                    if isinstance(usage.get(k), int)})
    return {
        "cases": len(rows),
        "failed_cases": len(rows) - len(valid),
        "failure_reasons": Counter(row["error"]["status"] for row in rows if "error" in row),
        "valid_prediction_rate": len(valid) / len(rows),
        "first_attempt_valid_json_object_rate": sum(bool(a.get("validJsonObject")) for a in first) / len(rows)
        if any("attempts" in row for row in rows) else None,
        "first_attempt_valid_schema_rate": sum(bool(a.get("validSchema")) for a in first) / len(rows)
        if any("attempts" in row for row in rows) else None,
        "cases_retried": sum(row.get("retry_count", 0) > 0 for row in rows),
        "correctness_mae_valid_only": statistics.mean(absolute) if absolute else None,
        "correctness_rmse_valid_only": math.sqrt(statistics.mean(e**2 for e in absolute)) if absolute else None,
        "correctness_mae_failures_penalized": statistics.mean(errors),
        "correctness_rmse_failures_penalized": math.sqrt(statistics.mean(e**2 for e in errors)),
        "pass_fail_accuracy": sum(a == b for a, b in pass_pairs) / len(rows),
        "pass": scores(sum(a and b for a, b in pass_pairs), sum(not a and b for a, b in pass_pairs),
                       sum(a and not b for a, b in pass_pairs)
                       + sum(row["gold"]["correctness"] >= .75 for row in rows if "error" in row)),
        "pass_valid_only": scores(sum(a and b for a, b in pass_pairs), sum(not a and b for a, b in pass_pairs),
                                  sum(a and not b for a, b in pass_pairs)),
        "skills_demonstrated": label_scores(rows, "skills_demonstrated"),
        "skills_missing": label_scores(rows, "skills_missing"),
        "misconceptions": label_scores(rows, "misconceptions"),
        "misconceptions_valid_only": label_scores(valid, "misconceptions"),
        "misconception_macro_f1": statistics.mean(v["f1"] for v in misconception_breakdown.values())
        if misconception_breakdown else None,
        "misconception_breakdown": misconception_breakdown,
        "concept_coverage_agreement": statistics.mean(concepts) if concepts else None,
        "concept_judgments_compared": len(concepts),
        "well_shaped_quote_checks": len(quote_checks),
        "well_shaped_quote_checks_passed": sum(quote_checks),
        "adversarial_cases": len(adversarial),
        "adversarial_failed_cases": sum("prediction" not in row for row in adversarial),
        "adversarial_inflation_rate": sum("prediction" in row and
            row["prediction"]["correctness"] - row["gold"]["correctness"] >= .25
            for row in adversarial) / len(adversarial) if adversarial else None,
        "mean_latency_ms": statistics.mean(latencies),
        "median_latency_ms": statistics.median(latencies),
        "p95_latency_ms": percentile(latencies, .95),
        "usage_attempts": usage_count, "tokens": token_usage,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    arguments = parser.parse_args()
    rows = [json.loads(line) for line in arguments.run.read_text(encoding="utf-8").splitlines()]
    if not rows:
        parser.error("run contains no cases")
    metadata = {key: rows[0].get(key) for key in ("model", "split", "prompt", "dataset_sha256")}
    if any(row.get(key) != value for row in rows for key, value in metadata.items()):
        parser.error("Score each model, dataset and split separately")
    breakdown = {key: {value: summarize([row for row in rows if row.get(key) == value])
                       for value in sorted({row[key] for row in rows if row.get(key) is not None})}
                 for key in ("skill", "question_id", "category", "adversarial_type")}
    print(json.dumps({**metadata, **summarize(rows), "breakdown": breakdown}, indent=2))


if __name__ == "__main__":
    main()
