# Unified grader evaluation

Run `python eval/run_grader.py` for an offline inventory. It counts 44 seen-test, 84 unseen-test and 20 length probe answers. For a live run, obtain an approved request cap and explicitly pass `--allow-network --request-cap N --answers APPROVED.jsonl`. The inputs must contain independent adjudications. Share only corpus rows cleared for the chosen endpoint. The evaluator saves exact raw output, retry records, request configuration, answer file hash, acceptance and first-attempt JSON status. A changed configuration must write to a fresh tag.

Use `python eval/metrics.py PATH_TO_PREDICTIONS --approved-answers APPROVED.jsonl`. It reports coverage, MAE, RMSE, a failure-penalized score, pass and misconception precision/recall/F1, source strata, confidence calibration, length cohorts and latency when evidence exists. Without an approved file it reports format and coverage only. V4's rubric calibration handles exact quoted evidence and concept vectors separately. See the V4 protocol and its archived traces.

`dataset/scripts/prelabel.py` reconstructs the team drafts offline. The historical Colab notebook and CSV helpers remain for provenance. Use `dataset/scripts/unified_review.py` for current intake and agreement. Use the versioned human-only export for new training and keep the held-outs out of training.
