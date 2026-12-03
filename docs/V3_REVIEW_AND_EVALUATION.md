# Human review and controlled evaluation

## Prioritized reviews

The six offline packets retain the V2 answer IDs and reviewer assignments. Within each packet, development and test cases precede train cases, and assigned overlaps come first within those bands. The role is visible and other reviews, label intentions, provenance and split flags are absent. Give each person only their files and the calibration sheet. Collect the first tranche promptly. Independent reviewers should avoid discussion until the coordinator has archived the original scores.

## Coordinator intake and freeze

Use a private copy of V3 source. Inspect each returned CSV against the assignment sheet and its author's assignment before importing. Keep returns, provisional decisions, and evaluation records private. From that source root:

```powershell
python dataset/scripts/import_labels.py <private-reviewer.csv> <reviewer-id> --dry-run
python dataset/scripts/import_labels.py <private-reviewer.csv> <reviewer-id>
python dataset/scripts/validate_dataset.py
python dataset/scripts/freeze_reviews.py <private-assignments.csv> <private-agreement.json>
```

The agreement JSON contains the disagreement queue and the two original reviews. Calculate statistics before making consensus edits. Keep the original CSVs immutable. The three flagged train/seen-test pairs need an independently documented disposition and rationale. Keep the frozen V2 catalogue and source row assignments for audit. If a pair is confirmed to leak, create a separately versioned eligible evaluation set and explain which member was excluded and why. Hold all subsets until the coordinator approves their membership, reference labels and overlap dispositions.

Only after the complete agreement and coverage requirements are met, and the team has signed one decision per corpus row, run:

```powershell
python dataset/scripts/freeze_reviews.py <private-assignments.csv> <private-agreement.json> --approved <private-approved.jsonl> --freeze-out <new-private-gold-dir>
```

A partial approved subset needs a signed membership list created before inference, original split tags, stated selection and exclusions, and actual per-question denominators. Mark such results as subset results. The candidate corpus and full-gold manifest are separate. The full freezer requires 89 assigned paired rows and .70 pass kappa, weighted kappa and mean label-set Jaccard, plus rubric coverage checks. The exact decision schema is in dataset/scripts/freeze_reviews.py.

## Approved-label training

The coordinator exports just the accepted train/dev cases for model work. The model trainer receives neither the held-out answers nor their labels. From PowerShell, with `$privateGold` pointing to the private frozen answers and `$fit` pointing to a new private train/dev export:

```powershell
Get-Content -LiteralPath $privateGold | Where-Object { ($_ | ConvertFrom-Json).split -in 'train','dev' } | Set-Content -LiteralPath $fit -Encoding utf8NoBOM
python model/qwen_grader.py train <new-r8-run> --answers $fit --rank 8 --learning-rate 0.00015 --epochs 1
python model/qwen_grader.py train <new-r16-run> --answers $fit --rank 16 --learning-rate 0.0001 --epochs 1
python model/qwen_grader.py serve --adapter <selected-run/adapter> --port 18735 --model-name adaptivegen-human
```

Verify row provenance and dataset hashes, concept and label distributions, and train/dev isolation first. Compare development grading and reliability as well as loss. Select and hash the adapter along with the exact checkpoint and decoding parameters before held-out inference. Human training uses the original endpoint output format. Compare it against the separately frozen concept-constrained prompted configuration.

## Evaluator-only held-out runs

The coordinator alone sets `GRADER_DATASET` to the approved reference file. Start a separate model listener for each required LoRA variant, and exercise each configuration against dev before freezing it. For final scoring, repeat the commands per seen and unseen split and once per frozen candidate. Use separate output files. Configuration includes model revision, adapter hash, prompt version, parser style, endpoint and decoding, along with exact input membership.

```powershell
$env:GRADER_DATASET = $privateGold
$env:GRADER_EVAL_SPLIT = 'test_seen'
$env:MODEL_API_URL = 'http://127.0.0.1:18731/v1/chat/completions'
$env:MODEL_NAME = 'Qwen/Qwen3-1.7B'
$env:MODEL_ASSESSMENT_STYLE = 'original'
Push-Location backend
mvn -B '-Dtest=GraderEvaluationTest' test
Pop-Location
python dataset/scripts/score_grader.py <new-backend-target-run.jsonl>
python dataset/scripts/rubric_baseline.py $privateGold test_seen <new-lexical-result.jsonl>
python dataset/scripts/score_grader.py <new-lexical-result.jsonl>
```

Run `test_unseen` separately. Use the matching model name and port for each adapter, and `grounded-schema` with a schema-capable listener for the concept grader. Include any authorized no-cost hosted endpoint using credential environment settings kept outside all artifacts. Compare raw JSON, schema, retry, accepted coverage, MAE, RMSE, pass F1, misconception precision/recall/F1, attribution checks, inflation and latency. Report accepted-only results with coverage and report all-case MAE/RMSE with error 1.0 for failures. Keep all abstentions, and keep lexical format metrics unavailable.

For uncertainty, resample questions within each split with all answers for each selected question together, using a fixed seed and identical resamples for every grader. Report paired percentile intervals, denominators and unstable small-question samples. Document genuine evidence observations separately from generation-format validity. Freeze the table and raw traces before inspecting held-out comparisons. Keep original Qwen if alternatives provide no defensible improvement.
