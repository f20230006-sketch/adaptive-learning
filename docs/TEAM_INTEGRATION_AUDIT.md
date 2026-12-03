# AdaptiveGen team integration audit

3 December 2026, Dubai

The original dirty `main` at `1eee82649a915f0f8d3dc229896dae239b205d3a` was captured before integration. The working-tree ZIP contains 157 source and selected reviewer files. The refs bundle and archive hash inventory preserve the local Git state and identify the verified V1–V4 baselines. Secrets, dependency caches and build outputs were excluded. The integration checkout holds `recovery/verified-v4-local` at `dd78162` and the two-commit incoming ancestry ending at `upstream/main` `dd74ac9`. The other incoming commit is `6aaf8ed`. The fetch found one upstream branch and no separate teammate branch. Both incoming commits carry the Git author name `Karishma-24`. The PDF identifies Krish as its author. Those records establish provenance for each artifact. Personal attribution beyond that needs team confirmation.

## Differences and resolution

| Area | Verified local release | Incoming branch | Integration |
|---|---|---|---|
| Catalogue | 33 stable rubric questions | 30 additions | Selectable 33 or 63 with original items identical |
| Dataset | 441 rows, 90 recorded human edits | 461 rows, 89 recorded human edits | Frozen 441 plus 20 separate probes, exact team files archived |
| Grading | Original Qwen and evidence-checked experimental modes | Prompt-v2, model confidence and offline evaluator | Optional prompt-v2, nullable confidence, original default, shared validation |
| Tutoring | Validated hint, diagnostic teaching suppression | Four intervention types proposed in handoff | Four opt-in model routes and the legacy hint path |
| Selection | Frozen hybrid, policy comparisons and diagnostic/instruction separation | Existing app path, proposed selector improvements | Original and frozen hybrid, new 63-item development run |
| Annotation | V4 model calibration, 17 paired blind cases | Qwen draft cache, CSV helpers, LoRA notebook | Version-matched suggestions, consolidated blind and assisted intake |
| Demo | Rehearsed local Qwen and 42-second recording | Hosted stack and proposed GPT-OSS | Unified local run verified, historical recording retained, hosted model unverified |

Fifteen files required Git conflict resolution. Configuration and ignore changes were combined. The 33-item catalogue, 441-answer corpus and original split file retain exact local reference bytes. The team snapshots remain independently reproducible. The Java gateway, assessment service, controller tests, and frontend retained their validated local contracts while adding explicit confidence and teaching features. The Python scripts retained archived proposal handling while removing promotion of unreviewed model outputs to reference labels. Hosted connection and schema settings are carried in local configuration.

## Dataset disagreement

The snapshots share 393 identical rows and 48 changed answer texts. For `a_q_classification_001_010` the frozen row records `human_edited` and the team row records `llm_generated`. All shared question IDs, splits and draft categories agree. The unified corpus uses the frozen text and source field for shared IDs. The ambiguity is retained in the per-row hash audit. No inference about the author of that edit follows from these rows.

The machine cache counts 215 zero, 52 quarter, 49 half, 27 three-quarter and 118 perfect-score drafts. Local credit and rubric checks cover 461 outputs. Only 413 match the selected text version, and the 48 others remain paired to the team text. Five adversarial drafts received perfect scores. Independent grades are needed to establish inflation. One draft in the intended misconception category omitted its controlled label. There are 181 train rows with empty misconception arrays. The cleaned cache does not contain provider response timing or a signed request manifest.
