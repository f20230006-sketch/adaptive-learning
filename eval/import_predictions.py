"""Turn the LoRA notebook's raw outputs into eval/results files that metrics.py can score.

Usage:  python eval/import_predictions.py lora_predictions.jsonl --model qwen3-1.7b-lora

Input lines: {"answer_id", "split", "raw", "latency_s"}. Each output is parsed and validated with
exactly the same rules as the API grader (grader_prompt.validate_evaluation), then written to
eval/results/<model>__<split>__run1.jsonl.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "dataset", "scripts"))

import catalog  # noqa: E402
import grader_prompt as gp  # noqa: E402
from groq_client import parse_json_object  # noqa: E402
from run_grader import result_path  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("predictions")
    parser.add_argument("--model", default="qwen3-1.7b-lora")
    arguments = parser.parse_args()

    questions, misconceptions, _ = catalog.load_catalog()
    skills = gp.load_skills()
    rows = {r["answer_id"]: r for _, r, _ in catalog.read_answers() if r is not None}
    outputs = {}
    with open(arguments.predictions, "r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            row = rows[item["answer_id"]]
            question = questions[row["question_id"]]
            parsed = parse_json_object(item.get("raw", ""))
            problems = gp.validate_evaluation(parsed, question, skills, misconceptions)
            record = {"answer_id": item["answer_id"], "split": row["split"], "model": arguments.model,
                      "prompt_version": gp.PROMPT_VERSION, "run": 1, "raw": item.get("raw", ""),
                      "parsed": parsed, "valid": not problems, "problems": problems,
                      "attempts": 1, "latency_s": item.get("latency_s")}
            outputs.setdefault(row["split"], []).append(record)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    for split, records in outputs.items():
        path = result_path(arguments.model, split, 1)
        with open(path, "w", encoding="utf-8") as out:
            for record in records:
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
        valid = sum(r["valid"] for r in records)
        print("%s: %d rows, %d valid -> %s" % (split, len(records), valid, path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
