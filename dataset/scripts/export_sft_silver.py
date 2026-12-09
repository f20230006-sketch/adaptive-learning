"""Export LoRA files for the grader study: train on LLM pre-labels, evaluate on human labels.

Usage:  python dataset/scripts/export_sft_silver.py [--out dataset/sft]

Writes:
  train.jsonl  265 train answers, target = LLM pre-label (prelabel_cache.jsonl, Qwen via Groq)
  dev.jsonl    48 dev answers, target = LLM pre-label (validation loss only)
  test.jsonl   148 prompts (test_seen, test_unseen, test_probe), no targets

Human labels are never used for training or validation. The test answers are scored afterwards
against dataset/gold/human-reviewed-v1.jsonl with eval/metrics.py, the same as the API grader.
The prompt is the same prompt-v2 request the API grader receives (grader_prompt.py).
Targets have no confidence field (the pre-labels have none), so LoRA calibration is not measured.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402
import grader_prompt as gp  # noqa: E402
import scoring  # noqa: E402
from unified_dataset import datasets  # noqa: E402

TEST = ("test_seen", "test_unseen", "test_probe")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=os.path.join(catalog.DATASET_DIR, "sft"))
    arguments = parser.parse_args()

    questions, misconceptions, _ = catalog.load_catalog()
    skills = gp.load_skills()
    _, team, _ = datasets()  # the text the pre-labels were made on
    cache = {}
    with open(os.path.join(catalog.DATASET_DIR, "prelabel_cache.jsonl"), encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                item = json.loads(line)
                cache[item["answer_id"]] = item["label"]

    os.makedirs(arguments.out, exist_ok=True)
    files = {name: open(os.path.join(arguments.out, name + ".jsonl"), "w", encoding="utf-8")
             for name in ("train", "dev", "test")}
    counts = {name: 0 for name in files}
    for row in team.values():
        question = questions[row["question_id"]]
        prompt = [{"role": "system", "content": gp.ASSESSMENT_INSTRUCTIONS},
                  {"role": "user", "content": gp.build_request(question, row["learner_answer"], skills, misconceptions)}]
        if row["split"] in TEST:
            record, name = {"answer_id": row["answer_id"], "split": row["split"], "prompt": prompt}, "test"
        else:
            label = cache[row["answer_id"]]
            demonstrated, missing = scoring.target_skill_lists(question, label["correctness"])
            target = {"correctness": label["correctness"], "skills_demonstrated": demonstrated,
                      "skills_missing": missing, "misconceptions": label["misconceptions"],
                      "evidence": label["evidence"]}
            problems = gp.validate_evaluation(target, question, skills, misconceptions)
            if problems:
                raise SystemExit("%s: target fails validation: %s" % (row["answer_id"], problems))
            record = {"answer_id": row["answer_id"], "split": row["split"], "prompt": prompt,
                      "completion": [{"role": "assistant", "content": json.dumps(target, ensure_ascii=False)}],
                      "target_source": "llm-prelabel"}
            name = row["split"]
        files[name].write(json.dumps(record, ensure_ascii=False) + "\n")
        counts[name] += 1
    for handle in files.values():
        handle.close()
    print("wrote %s: %s" % (arguments.out, ", ".join("%s %d" % item for item in counts.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
