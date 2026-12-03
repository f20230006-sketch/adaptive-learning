"""Grader metrics against gold (docs/DATASET_GUIDE.md section 9).

Usage:
  python eval/metrics.py eval/results/openai_gpt-oss-120b__test_unseen__run1.jsonl [more files...]
  python eval/metrics.py --consistency eval/results/openai_gpt-oss-120b__dev__run*.jsonl
  python eval/metrics.py --out eval/results/report.md <files...>

For each prediction file: JSON validity, correctness MAE (all and by category), pass/fail accuracy
and F1 at 0.75, misconception micro P/R/F1, adversarial inflation, mean latency. Only rows with
human gold are scored; silver (LLM) gold is never used for evaluation. With --consistency, the
files are treated as repeated runs of the same model and run-to-run agreement is reported.
"""

import argparse
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "dataset", "scripts"))

import catalog  # noqa: E402


def load(path):
    with open(path, "r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def human_gold(rows):
    return {r["answer_id"]: r for r in rows
            if r.get("gold") and r["gold"].get("source") != "llm_silver"}


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def score_file(path, gold_rows):
    preds = load(path)
    n = len(preds)
    valid = [p for p in preds if p["valid"]]
    scored = [p for p in valid if p["answer_id"] in gold_rows]
    out = {"file": os.path.basename(path), "rows": n,
           "json_valid": len(valid) / n if n else 0.0, "scored": len(scored)}
    if not scored:
        return out
    errors, by_cat = [], defaultdict(list)
    tp_pf = fp_pf = fn_pf = correct_pf = 0
    tp = fp = fn = 0
    inflated, adversarial = 0, 0
    for p in scored:
        row = gold_rows[p["answer_id"]]
        g, pr = row["gold"], p["parsed"]
        err = abs(pr["correctness"] - g["correctness"])
        errors.append(err)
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
    out["mae_by_category"] = {c: sum(v) / len(v) for c, v in sorted(by_cat.items())}
    out["passfail_acc"] = correct_pf / len(scored)
    out["passfail_f1"] = prf(tp_pf, fp_pf, fn_pf)[2]
    out["misc_p"], out["misc_r"], out["misc_f1"] = prf(tp, fp, fn)
    out["adv_inflation"] = inflated / adversarial if adversarial else None
    lat = [p.get("latency_s") for p in preds if p.get("latency_s") is not None]
    out["latency_s"] = sum(lat) / len(lat) if lat else None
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
        gold_rows = human_gold([r for _, r, _ in catalog.read_answers() if r is not None])
        results = [score_file(path, gold_rows) for path in arguments.files]
        cols = ["file", "rows", "scored", "json_valid", "mae", "passfail_acc", "passfail_f1",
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
        if not gold_rows:
            lines.append("\nWARNING: no human gold in answers.jsonl yet; run fill_gold.py first.")
    text = "\n".join(lines)
    print(text)
    if arguments.out:
        with open(arguments.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        print("\nwrote %s" % arguments.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
