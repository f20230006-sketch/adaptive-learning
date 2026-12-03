"""Run the prompt-v2 grader over dataset splits and save its predictions.

Usage:
  python eval/run_grader.py                                   # gpt-oss-120b on test_seen + test_unseen
  python eval/run_grader.py --splits dev --runs 3             # consistency runs on dev
  python eval/run_grader.py --model llama-3.3-70b-versatile   # another baseline

The request is built by dataset/scripts/grader_prompt.py, which mirrors the Java gateway, and the
output is validated with the same rules as AssessmentService. Resumable: rows already in the
output file are skipped. Output: eval/results/<model>__<split>__run<N>.jsonl, one line per answer:
  {answer_id, split, model, prompt_version, run, raw, parsed, valid, problems, latency_s}
The LoRA notebook writes the same format, so eval/metrics.py compares them directly.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "dataset", "scripts"))

import catalog  # noqa: E402
import grader_prompt as gp  # noqa: E402
from groq_client import GRADER_MODEL, ChatClient, parse_json_object  # noqa: E402

RESULTS = os.path.join(HERE, "results")


def result_path(model, split, run):
    safe = model.replace("/", "_")
    return os.path.join(RESULTS, "%s__%s__run%d.jsonl" % (safe, split, run))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=GRADER_MODEL)
    parser.add_argument("--splits", nargs="+", default=["test_seen", "test_unseen", "test_probe"])
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--retry-invalid", action="store_true",
                        help="one retry on invalid output, like a production retry")
    parser.add_argument("--answers", help="alternative answers.jsonl (e.g. writing-style variants)")
    parser.add_argument("--tag", default="", help="suffix for the output split name, e.g. 'style'")
    arguments = parser.parse_args()

    questions, misconceptions, _ = catalog.load_catalog()
    skills = gp.load_skills()
    rows = [row for _, row, _ in catalog.read_answers(arguments.answers) if row is not None]
    os.makedirs(RESULTS, exist_ok=True)
    client = ChatClient(arguments.model)

    for split in arguments.splits:
        subset = [row for row in rows if row["split"] == split]
        for run in range(1, arguments.runs + 1):
            name = split + (("_" + arguments.tag) if arguments.tag else "")
            path = result_path(arguments.model, name, run)
            done = set()
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as handle:
                    done = {json.loads(line)["answer_id"] for line in handle if line.strip()}
            todo = [row for row in subset if row["answer_id"] not in done]
            print("%s run %d: %d rows (%d already done) -> %s" % (name, run, len(todo), len(done), path))
            with open(path, "a", encoding="utf-8") as out:
                for index, row in enumerate(todo, 1):
                    question = questions[row["question_id"]]
                    request = gp.build_request(question, row["learner_answer"], skills, misconceptions)
                    tries = 2 if arguments.retry_invalid else 1
                    for attempt in range(tries):
                        raw, latency = client.complete(gp.ASSESSMENT_INSTRUCTIONS, request)
                        parsed = parse_json_object(raw)
                        problems = gp.validate_evaluation(parsed, question, skills, misconceptions)
                        if not problems:
                            break
                    record = {
                        "answer_id": row["answer_id"], "split": row["split"], "model": arguments.model,
                        "prompt_version": gp.PROMPT_VERSION, "run": run, "raw": raw,
                        "parsed": parsed, "valid": not problems, "problems": problems,
                        "attempts": attempt + 1, "latency_s": round(latency, 3),
                    }
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
                    out.flush()
                    if index % 10 == 0 or problems:
                        print("  [%d/%d] %s %s" % (index, len(todo), row["answer_id"],
                                                   "ok" if not problems else "INVALID: " + "; ".join(problems)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
