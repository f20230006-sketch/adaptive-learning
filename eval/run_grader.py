"""Plan or run bounded, explicitly authorized prompt-v2 evaluation."""

import argparse
from hashlib import sha256
from pathlib import Path
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# Accepted human references: fully adjudicated blind gold, or the reviewed set from make_gold.py.
REFERENCE_SOURCES = ("adjudicated-blind-human", "human-reviewed")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "dataset", "scripts"))

import catalog  # noqa: E402
from unified_dataset import candidates
import grader_prompt as gp  # noqa: E402
from groq_client import GRADER_MODEL, ChatClient  # noqa: E402

RESULTS = os.path.join(HERE, "results")


def result_path(model, split, run):
    safe = model.replace("/", "_")
    return os.path.join(RESULTS, "%s__%s__run%d.jsonl" % (safe, split, run))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=GRADER_MODEL)
    parser.add_argument("--allow-network", action="store_true")
    parser.add_argument("--splits", nargs="+", default=["test_seen", "test_unseen", "test_probe"])
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--retry-invalid", action="store_true",
                        help="one retry on invalid output, like a production retry")
    parser.add_argument("--answers", help="versioned JSONL with independently adjudicated references")
    parser.add_argument("--request-cap", type=int, default=0)
    parser.add_argument("--tag", default="", help="suffix for the output split name, e.g. 'style'")
    arguments = parser.parse_args()

    questions, misconceptions, _ = catalog.load_catalog()
    skills = gp.load_skills()
    rows = ([row for _, row, _ in catalog.read_answers(arguments.answers) if row is not None]
            if arguments.answers else list(candidates().values()))
    selected = [r for r in rows if r["split"] in arguments.splits]
    if not arguments.allow_network:
        print(json.dumps({"mode": "plan only", "model": arguments.model,
                          "cases_by_split": {s: sum(r["split"] == s for r in selected) for s in arguments.splits}}))
        return 0
    if arguments.runs < 1 or not arguments.answers or not selected or any(not r.get("gold") or r["gold"].get("source") not in REFERENCE_SOURCES for r in selected):
        parser.error("Hosted evaluation requires explicit independent approved references for every selected case")
    maximum = len(selected) * arguments.runs * (2 if arguments.retry_invalid else 1)
    if arguments.request_cap < maximum:
        parser.error(f"Set an authorized request cap covering at most {maximum} submissions")
    os.makedirs(RESULTS, exist_ok=True)
    input_digest = sha256(Path(arguments.answers).read_bytes()).hexdigest()
    run_config = {"answer_file_sha256":input_digest, "model":arguments.model,
                  "prompt_version":gp.PROMPT_VERSION, "retry_invalid":arguments.retry_invalid,
                  "validator_version":"java-parity-v1"}
    # Groq free tier allows ~8000 tokens/min (~6 grader calls); pace requests and wait out 429s.
    client = ChatClient(arguments.model, min_interval=10.0, max_retries=8)

    for split in arguments.splits:
        subset = [row for row in rows if row["split"] == split]
        for run in range(1, arguments.runs + 1):
            name = split + (("_" + arguments.tag) if arguments.tag else "")
            path = result_path(arguments.model, name, run)
            done = set()
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as handle:
                    for line in handle:
                        if not line.strip():
                            continue
                        row = json.loads(line)
                        if row.get("configuration") != run_config or row["answer_id"] in done:
                            raise ValueError(f"Incompatible or duplicated trace in {path}; choose a new tag")
                        done.add(row["answer_id"])
            todo = [row for row in subset if row["answer_id"] not in done]
            print("%s run %d: %d rows (%d already done) -> %s" % (name, run, len(todo), len(done), path))
            with open(path, "a", encoding="utf-8") as out:
                for index, row in enumerate(todo, 1):
                    question = questions[row["question_id"]]
                    request = gp.build_request(question, row["learner_answer"], skills, misconceptions)
                    tries = 2 if arguments.retry_invalid else 1
                    trace = []
                    for attempt in range(tries):
                        instructions = gp.ASSESSMENT_INSTRUCTIONS + (gp.JSON_RETRY_INSTRUCTION if attempt else "")
                        raw, latency = client.complete(instructions, request)
                        parsed = gp.parse_response(raw, retry=attempt > 0)
                        trace.append({"raw": raw, "json_valid": parsed is not None, "latency_s": latency})
                        problems = gp.validate_evaluation(parsed, question, skills, misconceptions)
                        if not problems:
                            break
                    record = {
                        "answer_id": row["answer_id"], "split": row["split"], "model": arguments.model,
                        "prompt_version": gp.PROMPT_VERSION, "run": run, "raw": raw,
                        "parsed": parsed, "valid": not problems, "problems": problems,
                        "configuration": run_config, "attempts": len(trace), "trace": trace,
                        "raw_json_valid": trace[0]["json_valid"],
                        "latency_s": round(sum(item["latency_s"] for item in trace), 3),
                    }
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
                    out.flush()
                    if index % 10 == 0 or problems:
                        print("  [%d/%d] %s %s" % (index, len(todo), row["answer_id"],
                                                   "ok" if not problems else "INVALID: " + "; ".join(problems)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
