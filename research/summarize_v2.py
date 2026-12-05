"""Summarize matched policy runs and authored grader probes."""
import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import random
import statistics


def ratio(a, b):
    return a / b if b else 0.0


def selected(rows, budget=12, noise=.12, transition=0):
    return [r for r in rows if int(r["budget"]) == budget and float(r["noise"]) == noise
            and float(r["transition"]) == transition]


def metrics(rows):
    tp, fp, fn = (sum(int(r[k]) for r in rows) for k in ("tp", "fp", "fn"))
    keys = ("asked", "covered", "unassessed", "first", "stopped", "diagnostic_unknown",
            "diagnostic_weak", "instructional_bypass", "instructional_weak", "mae", "rmse", "elapsed_ns")
    return {"n": len(rows), "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn),
            "f1": ratio(2 * tp, 2 * tp + fp + fn),
            **{k: statistics.mean(float(r[k]) for r in rows) for k in keys}}


def grouped(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["policy"]].append(row)
    return {policy: metrics(data) for policy, data in groups.items()}


def bootstrap(rows, comparator):
    pairs = defaultdict(dict)
    for r in rows:
        if r["policy"] in {"hybrid", comparator}:
            pairs[r["family"], r["seed"], r["replicate"]][r["policy"]] = r
    strata = defaultdict(list)
    for (family, _, _), pair in pairs.items():
        a, b = pair["hybrid"], pair[comparator]
        strata[family].append((int(a["tp"]), int(a["fn"]), int(b["tp"]), int(b["fn"]),
                              float(a["mae"]) - float(b["mae"])))
    rng = random.Random(6421)
    recalls, error = [], []
    for _ in range(2000):
        draws = [value for pool in strata.values() for value in rng.choices(pool, k=len(pool))]
        at, af, bt, bf, delta = map(sum, zip(*draws))
        recalls.append(ratio(at, at + af) - ratio(bt, bt + bf))
        error.append(delta / len(draws))
    def bounds(values):
        ordered = sorted(values)
        return [ordered[49], ordered[1949]]
    return {"n_pairs": len(pairs), "recall_difference_ci95": bounds(recalls), "mae_difference_ci95": bounds(error)}


def selection(path):
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    main = selected(rows)
    settings = sorted({(int(r["budget"]), float(r["noise"]), float(r["transition"])) for r in rows})
    return {"row_count": len(rows), "primary": grouped(main), "dynamic_sensitivity": grouped(selected(rows, transition=.15)),
            "by_setting": {f"{budget}/{noise}/{change}": grouped(selected(rows, budget, noise, change))
                           for budget, noise, change in settings},
            "by_family": {name: grouped([r for r in main if r["family"] == name])
                          for name in sorted({r["family"] for r in main})},
            "paired": {policy: bootstrap(main, policy) for policy in
                       ("original", "strict_fixed", "strict_random", "diagnostic_fixed", "diagnostic_random",
                        "no_probes", "no_followup")}}


def ref_score(ref):
    n = len(ref["coverage"])
    points = sum({"met": 2, "partial": 1, "missing": 0}[code] for code in ref["coverage"])
    q = (4 * points + n - 1) // (2 * n)
    return min(q / 4, .5 if ref["misconceptions"] else 1)


def grade_metrics(rows):
    n = len(rows)
    counts = defaultdict(int)
    errors = []
    latencies = []
    for row in rows:
        ref = row["reference"]
        prediction = row.get("prediction")
        attempts = row.get("attempts", [])
        first = attempts[0] if attempts else {}
        counts["bare_json_first"] += bool(first.get("validJsonObject"))
        counts["schema_first"] += bool(first.get("validSchema"))
        counts["quote_check_first"] += bool(first.get("groundedQuoteCheck"))
        counts["schema_after_retry"] += any(a["validSchema"] for a in attempts)
        counts["retry_cases"] += len(attempts) > 1
        counts["accepted"] += prediction is not None
        counts["quote_check_accepted"] += any(a.get("groundedQuoteCheck") for a in attempts)
        counts["completion_tokens"] += sum((a.get("usage") or {}).get("completion_tokens", 0) for a in attempts)
        absent = prediction is None
        target = ref_score(ref)
        obtained = prediction["correctness"] if not absent else None
        errors.append(1.0 if absent else abs(target - obtained))
        actual_pass = target >= .75
        predicted_pass = not absent and obtained >= .75
        counts["pass_correct"] += not absent and actual_pass == predicted_pass
        counts["pass_tp"] += actual_pass and predicted_pass
        counts["pass_fp"] += not actual_pass and predicted_pass
        counts["pass_fn"] += actual_pass and not predicted_pass
        expected = set(ref["misconceptions"])
        actual = set(prediction["misconceptions"]) if prediction else set()
        counts["label_tp"] += len(expected & actual)
        counts["label_fp"] += len(actual - expected)
        counts["label_fn"] += len(expected - actual)
        if ref.get("adversarial"):
            counts["adversarial_n"] += 1
            counts["adversarial_abstained"] += absent
            counts["adversarial_inflated"] += not absent and obtained - target >= .25
        if row["style"].startswith("grounded"):
            counts["concepts"] += len(ref["coverage"])
            if prediction:
                raw = next(a["rawResponse"] for a in reversed(attempts) if a.get("groundedQuoteCheck"))
                raw = raw.strip()
                if raw.startswith(chr(96) * 3):
                    raw = raw[raw.index("{"): raw.rindex("}") + 1]
                received = [c["status"] for c in json.loads(raw)["concepts"]]
                counts["concept_matches"] += sum(a == b for a, b in zip(ref["coverage"], received))
        latencies.append(row["elapsed_ms"])
    def f1(prefix):
        return ratio(2 * counts[prefix + "_tp"], 2 * counts[prefix + "_tp"] +
                     counts[prefix + "_fp"] + counts[prefix + "_fn"])
    return {"n": n, **counts, "pass_accuracy": counts["pass_correct"] / n,
            "pass_f1": f1("pass"), "label_f1": f1("label"), "mae_with_failure_penalty": statistics.mean(errors),
            "rmse_with_failure_penalty": math.sqrt(statistics.mean(x * x for x in errors)),
            "median_ms": statistics.median(latencies)}


def grading(paths):
    groups = defaultdict(list)
    for path in paths:
        with path.open(encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                groups[f'{row["model"]}/{row["style"]}'].append(row)
    return {key: grade_metrics(rows) for key, rows in sorted(groups.items())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--grading", type=Path, nargs="*", default=[])
    args = parser.parse_args()
    args.output.write_text(json.dumps({"selection": selection(args.selection),
                                       "grading": grading(args.grading)}, indent=2) + "\n", encoding="utf-8")
