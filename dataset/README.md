# Answer Dataset

Human-labelled learner answers for evaluating the prompted grader and training the Qwen3 LoRA
grader. Schema, scoring rules and splits live in [docs/DATASET_GUIDE.md](../docs/DATASET_GUIDE.md);
this file only says what is here and how to run things.

Built against `rubrics-v1` (33 questions, 38 misconception labels) and `prompt-v1`. This folder
sits at the repo root, not under `backend/src/main/resources`, so it never ships in the jar.

## Files

| Path | What it is |
|---|---|
| `answers.jsonl` | One answer per line, UTF-8. Generated from `source/`; do not hand-edit. |
| `splits.json` | `question_id` to split, plus which row splits each question split permits. |
| `source/*.json` | The authored answer text, one file per skill, plus `16_coverage_extras.json`. |
| `rubric_issues.md` | Rubric and label problems noticed while writing, for a future `rubrics-v2`. |
| `labelling_sheet.csv` | Generated annotator export. Gitignored; regenerate it, do not commit it. |
| `humanize_sheet.csv` | Generated list of rows to rewrite in real student voice. Gitignored. |
| `scripts/` | The four scripts below, Python 3 standard library only. |

`answers.jsonl` currently holds **441 rows**: 265 `train`, 44 `test_seen`, 48 `dev`,
84 `test_unseen`. Every row has `gold: null` and `labels: []` — nothing is labelled yet.

## Scripts

Run from the repo root. No arguments are needed unless listed.

```bash
python dataset/scripts/generate_answers.py          # source/*.json  ->  answers.jsonl
python dataset/scripts/generate_answers.py --check  # quota report, writes nothing
python dataset/scripts/validate_dataset.py          # schema + coverage report, exit 1 on error
python dataset/scripts/export_labelling_sheet.py    # answers.jsonl -> labelling_sheet.csv
python dataset/scripts/import_labels.py <sheet.csv> <annotator> [--dry-run]
python dataset/scripts/export_humanize_sheet.py            # -> humanize_sheet.csv (90 rows)
python dataset/scripts/import_humanized.py <sheet.csv> [--dry-run]
```

- **`generate_answers.py`** assigns `answer_id` and `split` and fills the fixed fields. The answer
  text is written by hand in `source/`; no model API is called. It fails if a question misses the
  12-row quota or does not mark exactly two `test_seen` rows.
- **`validate_dataset.py`** checks JSON per line, unique ids, known `question_id`, answer length,
  category and `adversarial_type` validity, `source`, split consistency against `splits.json`, and
  — once `gold` is filled — concept-coverage length, the five correctness anchors and allowed
  misconception ids. It then reports rows per question, category, split and adversarial type, the
  human-written share, and per-label coverage. Coverage shortfalls are warnings; schema faults are
  errors and exit 1. It also checks for near-duplicates with `difflib`: a held-out row that is
  0.6 or more similar to a `train` row of the same question is an error (paraphrase leakage), and
  two rows of the same question, category and target label at 0.7 or more are a warning.
- **`export_labelling_sheet.py`** writes the annotator sheet, grouped by question and shuffled
  within each question with a fixed seed (`--seed`, default 20251011). `category`,
  `adversarial_type`, `source`, `generator` and `target_misconceptions` are omitted so annotators
  stay blind. Questions with fewer than four concepts get `n/a` in the unused status columns.
- **`import_labels.py`** merges a filled sheet into each row's `labels` list under one annotator
  name. It validates the anchors and the allowed label ids and refuses to write anything if any
  row is bad. It never touches `gold`; adjudication does that.
- **`export_humanize_sheet.py`** picks 90 rows to be rewritten by a person, stratified by split
  in proportion to split size (so train is not left clean while dev and test get realistic) and
  round-robin over categories, with about 10 adversarial rows. `empty_or_junk` and `off_topic`
  are skipped, since there is nothing in them to rewrite in a human voice. Columns are
  `answer_id`, `question`, `expected_concepts`, `intended_quality`, `original_answer` and a blank
  `new_answer`.
- **`import_humanized.py`** replaces `learner_answer` with `new_answer` and sets `source` to
  `human_edited`, leaving id, category, split, targets, gold and labels untouched. It checks the
  1 to 4000 character limit and refuses to write if any row is bad. Re-run `validate_dataset.py`
  afterwards, because new text can collide with an existing row.
- `scripts/catalog.py` is the shared loader for the three catalog files and the allowed-label rule,
  which mirrors `CatalogService.misconceptionsFor`.

## Row fields beyond the guide

`target_misconceptions` records the labels an answer was *written* to express. It is generation
metadata, not gold, and it is hidden from annotators. `validate_dataset.py` measures label
coverage from it, which is how the "3 rows per label, 2 in train" rule is checked before any
labelling happens.

## State and what is left

- [x] folder, `splits.json`, scripts
- [x] 441 generated answers, quotas met per question
- [x] every one of the 38 labels targeted by at least 3 rows, at least 2 in `train`
- [x] every adversarial type on at least 8 rows
- [x] no near-duplicate leakage between held-out rows and `train`
- [ ] **at least 20% of rows `human_written` or `human_edited`** — currently 0%, see
      `rubric_issues.md` issue 11. Run `export_humanize_sheet.py`, fill in `new_answer` for the
      90 rows, then `import_humanized.py`. That reaches 20.4%.
- [ ] every row labelled, at least 20% double-labelled, agreement targets met
- [ ] disagreements adjudicated and `gold` filled
- [ ] tag `dataset-v1`
