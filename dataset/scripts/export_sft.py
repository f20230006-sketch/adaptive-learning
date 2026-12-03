"""Export LoRA training/eval files built from the real prompt-v1 request (DATASET_GUIDE section 8).

Usage:  python dataset/scripts/export_sft.py

Writes dataset/sft/:
  train.jsonl   train rows with gold   {"answer_id", "prompt": [system, user], "completion": [assistant]}
  dev.jsonl     dev rows with gold     same format, for validation loss
  test.jsonl    test_seen + test_unseen + test_probe {"answer_id", "split", "prompt": [system, user]}  (no answers)
Upload the sft/ folder to Colab together with eval/lora_qwen3_colab.ipynb.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402
import grader_prompt as gp  # noqa: E402

OUT = os.path.join(catalog.DATASET_DIR, "sft")


def main():
    questions, misconceptions, _ = catalog.load_catalog()
    skills = gp.load_skills()
    rows = [row for _, row, _ in catalog.read_answers() if row is not None]
    os.makedirs(OUT, exist_ok=True)
    files = {name: open(os.path.join(OUT, name + ".jsonl"), "w", encoding="utf-8")
             for name in ("train", "dev", "test")}
    counts = {name: 0 for name in files}
    missing_gold = 0
    for row in rows:
        question = questions[row["question_id"]]
        prompt = [
            {"role": "system", "content": gp.ASSESSMENT_INSTRUCTIONS},
            {"role": "user", "content": gp.build_request(question, row["learner_answer"], skills, misconceptions)},
        ]
        if row["split"] in ("test_seen", "test_unseen", "test_probe"):
            record = {"answer_id": row["answer_id"], "split": row["split"], "prompt": prompt}
            name = "test"
        else:
            gold = row.get("gold")
            if not gold or not gold.get("evidence"):
                missing_gold += 1
                continue
            target = {key: gold[key] for key in
                      ("correctness", "skills_demonstrated", "skills_missing", "misconceptions", "evidence")}
            record = {"answer_id": row["answer_id"], "prompt": prompt,
                      "completion": [{"role": "assistant",
                                      "content": json.dumps(target, ensure_ascii=False)}],
                      "gold_source": gold.get("source", "human")}
            name = row["split"]
        files[name].write(json.dumps(record, ensure_ascii=False) + "\n")
        counts[name] += 1
    for handle in files.values():
        handle.close()
    print("wrote %s: %s" % (OUT, ", ".join("%s %d" % item for item in counts.items())))
    if missing_gold:
        print("%d train/dev rows skipped: no gold or no evidence yet (run fill_gold.py)" % missing_gold)
    return 0


if __name__ == "__main__":
    sys.exit(main())
