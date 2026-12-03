# Grader evaluation

Python 3 standard library only. Put `GROQ_API_KEY=...` in `.env` at the repo root (gitignored).

| Step | Command |
|---|---|
| 1. LLM pre-label (qwen3.8-27b) | `python dataset/scripts/prelabel.py` |
| 2. Import as silver labels | `python dataset/scripts/import_labels.py dataset/prefilled_all.csv llm_prelabel` |
| 3. Humans correct held-out | edit `dataset/review_heldout.csv`, then `import_labels.py dataset/review_heldout.csv <name>` |
| 4. Second annotator, blind | fill `dataset/review_double_blind.csv`, then `import_labels.py ... <name2>` |
| 5. Agreement | `python dataset/scripts/agreement.py` |
| 6. Adjudicate | put agreed labels for the listed rows in a sheet, `import_labels.py <sheet> adjudicated` |
| 7. Gold | `python dataset/scripts/fill_gold.py` then `validate_dataset.py` |
| 8. Prompted baseline (gpt-oss-120b) | `python eval/run_grader.py` and `python eval/run_grader.py --splits dev --runs 3` |
| 9. Metrics | `python eval/metrics.py eval/results/*test_*run1.jsonl --out eval/results/report.md` and `--consistency eval/results/*dev__run*.jsonl` |
| 10. LoRA | `python dataset/scripts/export_sft.py`, run `eval/lora_qwen3_colab.ipynb`, then `python eval/import_predictions.py lora_predictions.jsonl` |

Only human gold is scored; silver (LLM) gold is used for training only. The pre-label model is
deliberately different from the graded model so gold is not seeded by the model under test.
