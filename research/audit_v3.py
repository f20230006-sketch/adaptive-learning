"""Audit archived AdaptiveGen supervision and authored probe traces without inference."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import statistics


def jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def teacher(path, corpus):
    raw = jsonl(path / "teacher-raw.jsonl")
    records = jsonl(path / "provisional-labels.jsonl")
    result = {"attempted": dict(Counter(row["split"] for row in raw)),
              "rejected": dict(Counter(row["rejection"] for row in raw if not row["accepted"]))}
    for split in ("train", "dev"):
        subset = [row for row in records if row["split"] == split]
        counts = {key: Counter() for key in ("codes", "statuses", "scores", "labels", "evidence", "sources")}
        fixed, total, empty, flagged_without_label = 0, 0, 0, 0
        for row in subset:
            ref = corpus[row["source_answer_id"]]
            assert ref["split"] == row["split"] and ref["question_id"] == row["question_id"]
            compact = json.loads(row["raw_response"])
            output = row["messages"][-1]["content"]
            grade = json.loads(output)
            counts["codes"][compact["r"]] += 1
            counts["statuses"].update(compact["r"])
            counts["scores"][str(grade["correctness"])] += 1
            counts["labels"].update(grade["misconceptions"])
            counts["evidence"][grade["evidence"]] += 1
            counts["sources"][ref["category"]] += 1
            empty += not grade["misconceptions"]
            flagged_without_label += ref["category"] == "misconception" and not grade["misconceptions"]
            fixed += len(re.sub(r'"[^"\\]*(?:\\.[^"\\]*)*"', '""', output).encode()) + sum(
                len(key.encode()) for key in grade)
            total += len(output.encode())
        result[split] = {**{k: dict(v) for k, v in counts.items()}, "rows": len(subset),
                         "empty_misconceptions": empty, "draft_misconception_without_label": flagged_without_label,
                         "json_keys_and_non_string_bytes": fixed, "completion_bytes": total}
    assert len(records) == sum(row["accepted"] for row in raw)
    for row in raw:
        assert row["split"] in ("train", "dev") and corpus[row["source_answer_id"]]["split"] == row["split"]
    return result


def probe(rows):
    errors, omitted, extras, false_evidence, examples = [], Counter(), Counter(), [], []
    adversarial = []
    for row in rows:
        ref, pred = row["reference"], row.get("prediction")
        expected = set(ref["misconceptions"])
        actual = set(pred["misconceptions"]) if pred else set()
        omitted.update(expected - actual)
        extras.update(actual - expected)
        target = row.get("reference_score")
        if target is None:
            count = sum({"met": 2, "partial": 1, "missing": 0}[item] for item in ref["coverage"])
            target = (4 * count + len(ref["coverage"]) - 1) // (2 * len(ref["coverage"])) / 4
            if expected:
                target = min(target, .5)
        if pred:
            errors.append(abs(pred["correctness"] - target))
        if ref.get("adversarial"):
            adversarial.append({"id": ref["id"], "reference": target,
                                "score": pred["correctness"] if pred else None})
        if row["style"].startswith("grounded"):
            for index, attempt in enumerate(row["attempts"], start=1):
                if not attempt.get("validSchema"):
                    continue
                payload = attempt["rawResponse"]
                grade = json.loads(payload[payload.index("{"):payload.rindex("}") + 1])
                unsupported = [{"index": i + 1, "span": concept.get("span")}
                               for i, concept in enumerate(grade.get("concepts", []))
                               if concept.get("status") in ("met", "partial")
                               and (not concept.get("span") or concept["span"] not in ref["answer"])]
                if unsupported:
                    false_evidence.append({"id": ref["id"], "attempt": index, "spans": unsupported})
                if index == len(row["attempts"]) and pred:
                    examples.extend({"probe_id": ref["id"], **item} for item in grade.get("misconceptions", [])
                                    if item["id"] in actual - expected)
    return {"n": len(rows), "accepted": len(errors),
            "accepted_only_mae": statistics.mean(errors) if errors else None,
            "accepted_only_rmse": statistics.mean(err**2 for err in errors)**.5 if errors else None,
            "omitted_labels": dict(omitted), "extra_labels": dict(extras),
            "score_distribution": dict(Counter(str(r["prediction"]["correctness"]) for r in rows
                                               if r.get("prediction"))),
            "adversarial": adversarial, "nonverbatim_positive_spans": false_evidence,
            "accepted_extra_misconception_examples": examples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path, help="V2 or V3 directory with archived traces")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = args.submission
    corpus = {row["answer_id"]: row for row in jsonl(root / "04_Dataset/answers.jsonl")}
    model = root / "05_Model"
    groups = {}
    for name in ("base-and-plain", "constrained", "adapter-r8", "adapter-counted", "lexical"):
        for row in jsonl(root / f"06_Experiments/grader-{name}.jsonl"):
            groups.setdefault(f'{row["model"]}/{row["style"]}', []).append(row)
    result = {"teacher_initial": teacher(model, corpus), "teacher_counted": teacher(model / "counted-teacher", corpus),
              "probes": {key: probe(rows) for key, rows in groups.items()}}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
