# Private annotation intake and reference freeze

Run from the isolated AdaptiveGen source checkout. The private coordinator folder is `D:/adaptive learning/AdaptiveGen_Team_Coordinator_2026`. Do not upload its contents to Git or send the folder to reviewers. The distributable reviewer folders only contain the relevant individual material.

## Supported CSV sources

Use the CSV exported directly from the corresponding HTML. Keep the original name on receipt. V3 primary and secondary, V4 calibration, and V4 paired calibration use the same frozen rubric fields. The unified packet adds `review_mode` and `answer_version`. The importer checks the original packet's answer, question, concepts and label choices. A prior review enters the unified count only when the reviewer is still assigned to that same answer and answer text, the evidence is complete, and the reviewer attests to independence.

- V3 primary or secondary use `archived-packets/v3/{reviewer}-primary.html` or `{reviewer}-secondary.html`.
- V4 individual calibration uses `archived-packets/v4-primary/{reviewer}-calibration-blind.html`.
- V4 paired calibration uses `archived-packets/v4-paired/{reviewer}-paired-calibration.html`.
- Unified returns use that reviewer's `{reviewer}-blind.html` under their distribution folder.

```powershell
$Private = 'D:/adaptive learning/AdaptiveGen_Team_Coordinator_2026'
# V3 primary example
python dataset/scripts/release_intake.py intake RETURN.csv "$Private/archived-packets/v3/krish-primary.html" "$Private/private-returns" --reviewer krish --exposure none
# V4 single calibration example
python dataset/scripts/release_intake.py intake RETURN.csv "$Private/archived-packets/v4-primary/yuvaraj-calibration-blind.html" "$Private/private-returns" --reviewer yuvaraj --exposure none
# V4 paired example
python dataset/scripts/release_intake.py intake RETURN.csv "$Private/archived-packets/v4-paired/karishma-paired-calibration.html" "$Private/private-returns" --reviewer karishma --exposure none
# Unified example
python dataset/scripts/release_intake.py intake RETURN.csv 'D:/adaptive learning/Team_Distribution_2026/Krish/krish-blind.html' "$Private/private-returns" --reviewer krish --exposure none
python dataset/scripts/release_intake.py status "$Private/assignments.json" "$Private/private-returns" "$Private/status-v1"
```

Confirm exposure before setting `none`. Use `ai`, `peer`, `both`, or `unknown` when applicable. If only part of a return was exposed, archive the full original first with the conservative exposure value. Ask for a reviewer-confirmed unaffected export before counting those rows as blind. The two original CSVs remain in the vault. Exact file duplicates are rejected by hash. Competing blind judgments by the same reviewer are excluded pending resolution. Keep the original returns, obtain documented reviewer confirmation, and use a fresh active vault containing only the accepted immutable entry folders for the superseding release. The private status report lists missing assignments, exclusions, review duplicates and disagreement records. Compute agreement before carrying out adjudication. Scoring fixtures never go in the private production vault.

## Explicit reference approval

Use a new output filename each freeze. After freezing, rerun the status command with `--approved PRIVATE_APPROVED_FREEZE.jsonl` to track each reviewed case through adjudication and record the approved file digest. Keep the approved subset with the coordinator. Each approval object has `answer_id`, `rubric` set to `rubrics-v1`, `answer_sha256`, `review_csv_sha256` as a map from each assigned reviewer to the preserved return digest, `status` set to `approved`, `adjudicator` as the third or an unassigned team member, `approved_on` as an ISO date, and a concrete `rationale`. Retain the adjudicator's real written approval separately. The `gold` object contains their explicit `correctness`, `concept_coverage`, `cap`, `misconceptions`, `skills_demonstrated`, `skills_missing`, and `evidence`. The utility checks row provenance, all assigned blind returns, the independent adjudicator and scoring rules. An approved subset may be smaller than the plan. Report the denominator and missing coverage. Never infer a grade from agreement or a model suggestion.

```powershell
python dataset/scripts/release_intake.py freeze "$Private/assignments.json" "$Private/private-returns" "$Private/approved-decisions-v1.json" "$Private/approved-evaluation-v1.jsonl"
python eval/metrics.py "$Private/PREDICTIONS.jsonl" --approved-answers "$Private/approved-evaluation-v1.jsonl" --out "$Private/evaluator-private.md"
```

The consolidated plan contains dev/test/probe cases only. It cannot authorize model training. The strict V4 question-disjoint regime has zero eligible rows in the original train partition. Once a separately versioned, question-disjoint human training and development set exists and its independent approval is verified, export it or run the local trainer with the approved file. Validate split membership before starting any run. The export uses prompt-v2. The preserved local trainer uses the original prompt.

```powershell
python dataset/scripts/export_sft.py --approved-answers "$Private/approved-train-dev.jsonl" --out "$Private/sft-v1"
python model/qwen_grader.py train "$Private/local-adapter-v1" --answers "$Private/approved-train-dev.jsonl" --rank 8 --seed 20261125
```

Use frozen predictions or evaluator-local inference before considering hosted calls. The optional prompt-v2 command below requires authorization for the chosen endpoint and the actual request count. For all 148 eligible evaluation cases with zero retries, the cap would be 148. Use the exact approved count if you have a smaller subset.

```powershell
python eval/run_grader.py --model MODEL_ID --answers "$Private/approved-evaluation-v1.jsonl" --allow-network --request-cap APPROVED_COUNT --tag approved-v1
```
