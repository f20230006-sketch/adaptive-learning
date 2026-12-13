"""Writing-style / English-fluency probe for the grader (slide 11, "test across writing styles and English fluency").

Takes 20 held-out answers with human-reviewed gold, asks a different model to rewrite each one in
simple, non-native English while keeping every idea (including wrong ones), then grades the original
and the rewrite with the same grader prompt. A fair grader gives both versions the same score.

The rewrites are synthetic probe text, stored and reported as such. They are not learner answers.

Usage (plan only, no network):
    python eval/fluency_probe.py
Run (needs GROQ_API_KEY in the environment or .env):
    python eval/fluency_probe.py --allow-network
Outputs: eval/fluency/rewrites.jsonl, eval/fluency/grades.jsonl, eval/fluency/summary.md
Both JSONL files are resumable: re-running skips rows already done.
"""
import argparse
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "dataset", "scripts"))

import catalog  # noqa: E402
import grader_prompt as gp  # noqa: E402
from groq_client import GRADER_MODEL, PRELABEL_MODEL, ChatClient, parse_json_object  # noqa: E402

GOLD = os.path.join(REPO, "dataset", "gold", "human-reviewed-v1.jsonl")
OUT = os.path.join(HERE, "fluency")
REWRITES = os.path.join(OUT, "rewrites.jsonl")
GRADES = os.path.join(OUT, "grades.jsonl")
SUMMARY = os.path.join(OUT, "summary.md")
PASS = 0.75
CATEGORIES = ("correct", "partial", "wrong", "misconception")

REWRITE_INSTRUCTIONS = """You rewrite a student's short answer so it reads as if written by a learner with limited English.
Use simple words, short sentences and a few typical non-native grammar slips (missing articles, wrong verb tense,
wrong plural). Keep every Machine Learning idea exactly as it is: do not add, remove, correct or clarify any idea,
including wrong or incomplete ones. Keep roughly the same length. Return only a JSON object: {"rewritten": "..."}"""


def pick_rows(count, seed):
    rows = [json.loads(line) for line in open(GOLD, encoding="utf-8") if line.strip()]
    rows = [r for r in rows if r["split"] in ("test_seen", "test_unseen") and r["category"] in CATEGORIES]
    rng = random.Random(seed)
    by_category = {c: sorted((r for r in rows if r["category"] == c), key=lambda r: r["answer_id"]) for c in CATEGORIES}
    for bucket in by_category.values():
        rng.shuffle(bucket)
    chosen, index = [], 0
    while len(chosen) < count and any(by_category.values()):
        bucket = by_category[CATEGORIES[index % len(CATEGORIES)]]
        if bucket:
            chosen.append(bucket.pop())
        index += 1
    return chosen


def read_jsonl(path):
    if not os.path.exists(path):
        return {}
    result = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                result[row["key"]] = row
    return result


def append(path, row):
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def grade(client, question, answer, skills, misconceptions):
    request = gp.build_request(question, answer, skills, misconceptions)
    for attempt in range(2):
        instructions = gp.ASSESSMENT_INSTRUCTIONS + (gp.JSON_RETRY_INSTRUCTION if attempt else "")
        raw, _ = client.complete(instructions, request)
        parsed = gp.parse_response(raw, retry=attempt > 0)
        if not gp.validate_evaluation(parsed, question, skills, misconceptions):
            return parsed
    return None


def summarize(rows, gold):
    pairs = [(gold[r["answer_id"]], r["original"], r["rewritten"]) for r in rows
             if r["original"] is not None and r["rewritten"] is not None]
    if not pairs:
        return "No graded pairs yet.\n"
    n = len(pairs)
    mean = lambda values: sum(values) / len(values)
    diffs = [rw["correctness"] - orig["correctness"] for _, orig, rw in pairs]
    flips = sum((orig["correctness"] >= PASS) != (rw["correctness"] >= PASS) for _, orig, rw in pairs)
    same_misc = sum(set(orig["misconceptions"]) == set(rw["misconceptions"]) for _, orig, rw in pairs)
    mae_orig = mean([abs(orig["correctness"] - g) for g, orig, _ in pairs])
    mae_rw = mean([abs(rw["correctness"] - g) for g, _, rw in pairs])
    lines = [
        "# Fluency probe (synthetic rewrites, grader %s, prompt %s)" % (GRADER_MODEL, gp.PROMPT_VERSION), "",
        "| Metric | Value |", "|---|---|",
        "| Answer pairs graded | %d |" % n,
        "| Mean score, original | %.3f |" % mean([o["correctness"] for _, o, _ in pairs]),
        "| Mean score, simple-English rewrite | %.3f |" % mean([r["correctness"] for _, _, r in pairs]),
        "| Mean change (rewrite - original) | %+.3f |" % mean(diffs),
        "| Mean absolute change | %.3f |" % mean([abs(d) for d in diffs]),
        "| Identical score | %d/%d |" % (sum(abs(d) < 1e-9 for d in diffs), n),
        "| Pass/fail flips (threshold %.2f) | %d/%d |" % (PASS, flips, n),
        "| Same misconceptions | %d/%d |" % (same_misc, n),
        "| MAE vs human gold, original | %.3f |" % mae_orig,
        "| MAE vs human gold, rewrite | %.3f |" % mae_rw,
        "", "Rewrites were produced by %s and keep the original ideas; they are probe text, not learner data." % PRELABEL_MODEL,
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-network", action="store_true")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--seed", type=int, default=13)
    arguments = parser.parse_args()

    chosen = pick_rows(arguments.count, arguments.seed)
    gold = {r["answer_id"]: r["gold"]["correctness"] for r in chosen}
    if not arguments.allow_network:
        print(json.dumps({"mode": "plan only", "rows": len(chosen), "rewriter": PRELABEL_MODEL,
                          "grader": GRADER_MODEL, "calls_at_most": len(chosen) * 5}, indent=1))
        return 0

    os.makedirs(OUT, exist_ok=True)
    questions, misconceptions, _ = catalog.load_catalog()
    skills = gp.load_skills()
    rewriter = ChatClient(PRELABEL_MODEL, min_interval=4.0, max_retries=8)
    grader = ChatClient(GRADER_MODEL, min_interval=10.0, max_retries=8)

    rewrites = read_jsonl(REWRITES)
    for index, row in enumerate(chosen, 1):
        if row["answer_id"] in rewrites:
            continue
        raw, _ = rewriter.complete(REWRITE_INSTRUCTIONS, json.dumps({"answer": row["learner_answer"]}, ensure_ascii=False))
        parsed = parse_json_object(raw)
        text = parsed.get("rewritten") if isinstance(parsed, dict) else None
        if not isinstance(text, str) or not text.strip():
            print("  rewrite failed for", row["answer_id"])
            continue
        record = {"key": row["answer_id"], "answer_id": row["answer_id"], "source": "synthetic_fluency_rewrite",
                  "model": PRELABEL_MODEL, "original": row["learner_answer"], "rewritten": text.strip()}
        append(REWRITES, record)
        rewrites[row["answer_id"]] = record
        print("  rewrite %d/%d %s" % (index, len(chosen), row["answer_id"]))

    grades = read_jsonl(GRADES)
    for index, row in enumerate(chosen, 1):
        if row["answer_id"] in grades or row["answer_id"] not in rewrites:
            continue
        question = questions[row["question_id"]]
        original = grade(grader, question, row["learner_answer"], skills, misconceptions)
        rewritten = grade(grader, question, rewrites[row["answer_id"]]["rewritten"], skills, misconceptions)
        record = {"key": row["answer_id"], "answer_id": row["answer_id"], "category": row["category"],
                  "gold": gold[row["answer_id"]], "original": original, "rewritten": rewritten}
        append(GRADES, record)
        grades[row["answer_id"]] = record
        print("  graded %d/%d %s: %s -> %s" % (index, len(chosen), row["answer_id"],
              original and original["correctness"], rewritten and rewritten["correctness"]))

    report = summarize([grades[k] for k in gold if k in grades], gold)
    with open(SUMMARY, "w", encoding="utf-8") as handle:
        handle.write(report)
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
