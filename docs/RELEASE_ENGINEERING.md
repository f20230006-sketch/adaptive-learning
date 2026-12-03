# Team release engineering

The preserved source baseline is `2f1cad5` on `integration/unified-2026`. The readiness changes are narrowly scoped to teaching safeguards and the private review intake workflow. The recovered V1–V4 and unified ZIPs remain frozen. The archive deliberately omits coordinator data and application credentials.

The prompt-v2 counterexample credited explanations absent from the learner's text. Its numeric score, labels and evidence field passed the existing structural rules. Prompt-v2 asks for a quote-free rationale, so the validator can check presence and schema but cannot establish entailment. The rubric itself clearly distinguishes a label from an input. The main failure was semantic grading with overconfident self-reporting, and the prompt and validation contracts allowed it through. Original Qwen remains the classroom model. Its known limitations still apply. Neither signed label calibration nor held-out tuning was performed.

In typed teaching, the original prompt supplied the current question, rubric and evaluation. Multiple returned interventions restated the task answer despite the instruction. The service now selects the real next item before requesting generated tutoring. It uses static guidance when the adjacent tasks share a skill, explicit prereqs or substantial rubric vocabulary. It suppresses detected quote-like concepts and numeric answers when generated tutoring is permitted. The next item and its rubric stay local. This lexical check cannot recognize every paraphrase. The classroom launcher uses `TEACHING_POLICY=process`, a static clue without rubric content. The previous legacy hint configuration is available via `-VerifiedLegacyTeaching`. The recorded V3 fallback remains in the release.

## Publish only after authorization

Run these in the isolated unified checkout. Its `origin` points at the local original checkout. `upstream` points at GitHub. Confirm GitHub access before pushing. This refspec publishes only the named review branch and the commands request neither force nor merge.

```powershell
git status --short --branch
git log -2 --oneline
git remote get-url --push upstream
git push upstream HEAD:refs/heads/integration/unified-2026
gh pr create --repo f20230006-sketch/adaptive-learning --base main --head integration/unified-2026 --title 'Review AdaptiveGen unified release' --body-file docs/TEAM_PR_BODY.md
```

Review the PR, deployment credentials and release checklist separately before any merge or deployment. Hosted authentication, revision and inference remain unverified.
