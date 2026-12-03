# Grader evaluation

Python 3 standard library only. Put `GROQ_API_KEY=...` in `.env` at the repo root (gitignored).

| Step | Command |
|---|---|
| 1. LLM pre-label (qwen3.8-27b) | `python dataset/scripts/prelabel.py` |
| 2. Import as silver labels | `python dataset/scripts/import_labels.py dataset/prefilled_all.csv llm_prelabel` |
| 3. Split the work | `python dataset/scripts/split_review.py --people <a> <b> <c> --blind <c>` → `review_<name>.csv` each + `review_blind_<c>.csv` |
| 3b. Humans correct held-out | each person fixes their `review_<name>.csv`, then `import_labels.py dataset/review_<name>.csv <name>` |
| 4. Second annotator, blind | `<c>` fills `review_blind_<c>.csv` from scratch, then `import_labels.py dataset/review_blind_<c>.csv <c>` |
| 5. Agreement | `python dataset/scripts/agreement.py --second <c>` |
| 6. Adjudicate | put agreed labels for the listed rows in a sheet, `import_labels.py <sheet> adjudicated` |
| 7. Gold | `python dataset/scripts/fill_gold.py` then `validate_dataset.py` |
| 8. Prompted baseline (gpt-oss-120b) | `python eval/run_grader.py` and `python eval/run_grader.py --splits dev --runs 3` |
| 9. Metrics | `python eval/metrics.py eval/results/*test_*run1.jsonl --out eval/results/report.md` and `--consistency eval/results/*dev__run*.jsonl` |
| 10. LoRA | `python dataset/scripts/export_sft.py`, run `eval/lora_qwen3_colab.ipynb`, then `python eval/import_predictions.py lora_predictions.jsonl` |

Only human gold is scored; silver (LLM) gold is used for training only. The pre-label model is
deliberately different from the graded model so gold is not seeded by the model under test.

**prompt-v2 (3 Dec):** the grader also returns `confidence` (0–1). It is optional in validation, so
the LoRA (trained on gold, which has no confidence) still validates. `metrics.py` adds a calibration
table (ECE, MAE at confidence >= 0.8 vs < 0.8) and a length check (answer word count vs predicted
and gold score). Run every grader on prompt-v2; `prompt-v1` stays tagged for history.
