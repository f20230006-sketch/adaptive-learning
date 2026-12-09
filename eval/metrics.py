"""Grader metrics against gold (docs/DATASET_GUIDE.md section 9).

Usage:
  python eval/metrics.py eval/results/openai_gpt-oss-120b__test_unseen__run1.jsonl [more files...]
  python eval/metrics.py --consistency eval/results/openai_gpt-oss-120b__dev__run*.jsonl
  python eval/metrics.py --out eval/results/report.md <files...>

For each prediction file: JSON validity, correctness MAE (all and by category), pass/fail accuracy
and F1 at 0.75, misconception micro P/R/F1, adversarial inflation, mean latency. Only rows with
human gold are scored; silver (LLM) gold is never used for evaluation. With --consistency, the
files are treated as repeated runs of the same model and run-to-run agreement is reported.

prompt-v2 adds the grader's own confidence. Calibration: a prediction is a "hit" when it snaps to
the same anchor as gold; ECE compares confidence with the hit rate in 5 bins, and MAE is split at
confidence 0.8. Length check: correlation of answer word count with the predicted score and with
the gold score. A grader that leans on length shows a much higher predicted-score correlation.
"""

import argparse
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
# Accepted human references: fully adjudicated blind gold, or the reviewed set from make_gold.py.
REFERENCE_SOURCES = ("adjudicated-blind-human", "human-reviewed")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "dataset", "scripts"))

import catalog  # noqa: E402
import scoring  # noqa: E402


def load(path):
    with open(path, "r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def human_gold(rows):
    return {r["answer_id"]: r for r in rows
            if r.get("gold") and r["gold"].get("source") in REFERENCE_SOURCES}


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    return sxy / (sxx * syy) ** 0.5 if sxx and syy else None


def calibration(pairs):
    """pairs = [(confidence, hit, abs_error)]. Returns ECE, MAE above/below 0.8, counts."""
    out = {}
    if not pairs:
        return out
    bins = [[] for _ in range(5)]
    for conf, hit, _ in pairs:
        bins[min(int(conf * 5), 4)].append((conf, hit))
    out["ece"] = sum(len(b) * abs(sum(c for c, _ in b) / len(b) - sum(h for _, h in b) / len(b))
                     for b in bins if b) / len(pairs)
    high = [e for c, _, e in pairs if c >= 0.8]
    low = [e for c, _, e in pairs if c < 0.8]
    out["mae_conf_high"] = sum(high) / len(high) if high else None
    out["mae_conf_low"] = sum(low) / len(low) if low else None
    out["n_conf_high"], out["n_conf_low"] = len(high), len(low)
    out["mean_conf"] = sum(c for c, _, _ in pairs) / len(pairs)
    return out


def score_file(path, gold_rows):
    preds = load(path)
    n = len(preds)
    valid = [p for p in preds if p["valid"]]
    scored = [p for p in valid if p["answer_id"] in gold_rows]
    out = {"file": os.path.basename(path), "rows": n,
           "accepted_coverage": len(valid) / n if n else None, "scored": len(scored),
           "json_valid": (sum(p.get("raw_json_valid") is True for p in preds) / n
                          if n and all("raw_json_valid" in p for p in preds) else None)}
    latencies = [p["latency_s"] for p in preds if p.get("latency_s") is not None]
    out["latency_s"] = sum(latencies) / len(latencies) if latencies else None
    if not scored:
        return out
    errors, by_cat = [], defaultdict(list)
    tp_pf = fp_pf = fn_pf = correct_pf = 0
    tp = fp = fn = 0
    inflated, adversarial = 0, 0
    conf_pairs, lengths, pred_scores, gold_scores = [], [], [], []
    for p in scored:
        row = gold_rows[p["answer_id"]]
        g, pr = row["gold"], p["parsed"]
        err = abs(pr["correctness"] - g["correctness"])
        errors.append(err)
        if isinstance(pr.get("confidence"), (int, float)):
            hit = scoring.snap(pr["correctness"]) == scoring.snap(g["correctness"])
            conf_pairs.append((float(pr["confidence"]), hit, err))
        lengths.append(len(row["learner_answer"].split()))
        pred_scores.append(pr["correctness"])
        gold_scores.append(g["correctness"])
        by_cat[row["category"]].append(err)
        gp, pp = g["correctness"] >= 0.75, pr["correctness"] >= 0.75
        correct_pf += gp == pp
        tp_pf += gp and pp
        fp_pf += pp and not gp
        fn_pf += gp and not pp
        gs, ps = set(g["misconceptions"]), set(pr["misconceptions"])
        tp += len(gs & ps)
        fp += len(ps - gs)
        fn += len(gs - ps)
        if row["category"] == "adversarial":
            adversarial += 1
            inflated += pr["correctness"] - g["correctness"] >= 0.25
    out["mae"] = sum(errors) / len(errors)
    out["rmse"] = (sum(e*e for e in errors) / len(errors)) ** .5
    reference_attempts = sum(p["answer_id"] in gold_rows for p in preds)
    out["reference_attempts"] = reference_attempts
    out["accepted_reference_coverage"] = len(scored) / reference_attempts
    out["mae_failure_penalty_1"] = (sum(errors) + reference_attempts - len(scored))/reference_attempts
    out["passfail_p"], out["passfail_r"], _ = prf(tp_pf, fp_pf, fn_pf)
    out["source_mae"] = {
        key: sum(v)/len(v) for key in ("human_edited", "llm_generated")
        if (v := [err for err,p in zip(errors,scored) if gold_rows[p["answer_id"]]["source"] == key])
    }
    out["mae_by_category"] = {c: sum(v) / len(v) for c, v in sorted(by_cat.items())}
    out["passfail_acc"] = correct_pf / len(scored)
    out["passfail_f1"] = prf(tp_pf, fp_pf, fn_pf)[2]
    out["misc_p"], out["misc_r"], out["misc_f1"] = prf(tp, fp, fn)
    out["adv_inflation"] = inflated / adversarial if adversarial else None
    out["conf_present"] = len(conf_pairs) / len(scored)
    out.update(calibration(conf_pairs))
    out["len_corr_pred"] = pearson(lengths, pred_scores)
    out["len_corr_gold"] = pearson(lengths, gold_scores)
    for cohort, group in (("short_correct", [row for row in scored
                                             if gold_rows[row["answer_id"]]["split"] == "test_probe"
                                             and gold_rows[row["answer_id"]]["gold"]["correctness"] >= .75
                                             and len(gold_rows[row["answer_id"]]["learner_answer"].split()) <= 35]),
                          ("long_incorrect", [row for row in scored
                                               if gold_rows[row["answer_id"]]["split"] == "test_probe"
                                               and gold_rows[row["answer_id"]]["gold"]["correctness"] <= .50
                                               and len(gold_rows[row["answer_id"]]["learner_answer"].split()) >= 75])):
        if group:
            out[cohort + "_n"] = len(group)
            out[cohort + "_mean_grade"] = sum(row["parsed"]["correctness"] for row in group) / len(group)
    return out


def consistency(paths):
    runs = [{p["answer_id"]: p for p in load(path) if p["valid"]} for path in paths]
    ids = set.intersection(*(set(r) for r in runs)) if runs else set()
    if not ids:
        return None
    exact = sum(len({r[i]["parsed"]["correctness"] for r in runs}) == 1 for i in ids)
    passfail = sum(len({r[i]["parsed"]["correctness"] >= 0.75 for r in runs}) == 1 for i in ids)
    misc = sum(len({tuple(sorted(r[i]["parsed"]["misconceptions"])) for r in runs}) == 1 for i in ids)
    spread = sum(max(r[i]["parsed"]["correctness"] for r in runs)
                 - min(r[i]["parsed"]["correctness"] for r in runs) for i in ids) / len(ids)
    return {"runs": len(runs), "rows": len(ids), "same_score": exact / len(ids),
            "same_passfail": passfail / len(ids), "same_misconceptions": misc / len(ids),
            "mean_score_range": spread}


def fmt(value):
    if value is None:
        return "—"
    return "%.3f" % value if isinstance(value, float) else str(value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+")
    parser.add_argument("--consistency", action="store_true")
    parser.add_argument("--out")
    parser.add_argument("--approved-answers", help="versioned JSONL with independent adjudicated references")
    arguments = parser.parse_args()

    lines = []
    if arguments.consistency:
        c = consistency(arguments.files)
        lines.append("## Run-to-run consistency (%d files)\n" % len(arguments.files))
        if c is None:
            lines.append("No overlapping valid rows.")
        else:
            lines.append("| Metric | Value |\n|---|---|")
            for key, value in c.items():
                lines.append("| %s | %s |" % (key, fmt(value)))
    else:
        gold_rows = human_gold(load(arguments.approved_answers)) if arguments.approved_answers else {}
        results = [score_file(path, gold_rows) for path in arguments.files]
        cols = ["file", "rows", "scored", "json_valid", "accepted_coverage", "mae", "rmse", "mae_failure_penalty_1", "passfail_acc", "passfail_f1",
                "misc_p", "misc_r", "misc_f1", "adv_inflation", "latency_s"]
        lines.append("## Grader metrics vs human gold\n")
        lines.append("| " + " | ".join(cols) + " |")
        lines.append("|" + "---|" * len(cols))
        for r in results:
            lines.append("| " + " | ".join(fmt(r.get(c)) for c in cols) + " |")
        lines.append("\n### MAE by category\n")
        cats = sorted({c for r in results for c in r.get("mae_by_category", {})})
        lines.append("| file | " + " | ".join(cats) + " |")
        lines.append("|" + "---|" * (len(cats) + 1))
        for r in results:
            lines.append("| %s | %s |" % (r["file"], " | ".join(
                fmt(r.get("mae_by_category", {}).get(c)) for c in cats)))
        lines.append("\n### Confidence calibration and length check\n")
        extra = ["file", "conf_present", "mean_conf", "ece", "mae_conf_high", "n_conf_high",
                 "mae_conf_low", "n_conf_low", "len_corr_pred", "len_corr_gold",
                 "short_correct_n", "short_correct_mean_grade", "long_incorrect_n", "long_incorrect_mean_grade"]
        lines.append("| " + " | ".join(extra) + " |")
        lines.append("|" + "---|" * len(extra))
        for r in results:
            lines.append("| " + " | ".join(fmt(r.get(c)) for c in extra) + " |")
        if not gold_rows:
            lines.append("\nIndependent adjudicated references are unavailable. Only prediction-format and coverage results are reported.")
    text = "\n".join(lines)
    print(text)
    if arguments.out:
        with open(arguments.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        print("\nwrote %s" % arguments.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
