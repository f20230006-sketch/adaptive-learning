# AdaptiveGen project status

## V2 verification on 3 December 2026

The opt-in hybrid policy and the original default both pass Java verification. Real local Qwen inference was exercised on two diverging trajectories and both recovered after restart. Browser and reviewer packet exercises passed. Frozen simulation and exploratory grading are recorded in the V2 package.

At 12 items and 0.12 added score noise, gap recall was 25.2% for original adaptive, 66.9% for hybrid, 73.0% for diagnostic fixed and 72.9% for diagnostic random. Hybrid instructional bypasses were zero. The matched diagnostic baselines used the same permission. The original Qwen grader remains the default.

The fixed dataset has 441 candidate responses and zero approved human gold labels. Held-out grader evaluation, pilot learning gains, independent teaching ratings, and authenticated hosted inference are externally blocked. The Cloudflare frontend responded and Render requests timed out in the V2 audit.

## V1 status retained for history

Evidence date 2 December 2026 (Dubai). Presentation 10 December, S23, 2:00–2:15 p.m.

| Area | State | Evidence |
| --- | --- | --- |
| Recover nested source and preserve local edits | VERIFIED_COMPLETE | Git main and fetched origin/main matched at 1eee826. Existing uncommitted work and human rewrites were preserved. |
| Frontend and backend build | VERIFIED_COMPLETE | Vite lint and production build plus Maven verification. Counts and commands in the verification report. |
| Learner state and assessment hardening | VERIFIED_COMPLETE | Schema checks, bounded retry, distinct HTTP error handling, conditional update with one history event, and prerequisite checks on reassessment. |
| Local real-model learner QA | VERIFIED_COMPLETE | Two scripted learner trajectories with real Qwen3 inference, 66.12 s API rehearsal, 26.21 s browser rehearsal and persistence across local H2 restart. |
| Public frontend, API health and CORS | VERIFIED_COMPLETE | HTTP 200 from both services, expected allowed origin, database query protected health. Two other backend requests timed out. |
| Hosted signed-in inference and restart retention | EXTERNAL_BLOCKER | Deployment commit, provider and PostgreSQL configuration require deployment account evidence. Public checks did not establish the signed-in workflow. |
| Dataset schema and composition | VERIFIED_COMPLETE | 441 valid rows, 90 human edits, 15 skills, 33 questions, 38 rubric misconception IDs. |
| Candidate leakage disposition | HUMAN_INPUT_REQUIRED | Three punctuation-normalized same-question train/seen-test pairs at 0.60 or higher. Review before freezing. |
| Blind review assignment and workflow | VERIFIED_COMPLETE | Six browser packets, 147 primaries per reviewer and 89 distinct independent second reviews. |
| Human labels, agreement and gold freeze | HUMAN_INPUT_REQUIRED | Zero reviews and zero gold rows at audit. Freeze tool enforces pre-adjudication agreement and explicit approval. |
| Qwen LoRA engineering smoke | VERIFIED_COMPLETE | Four GPU steps, checkpoint, adapter and separately reloaded inference. Assistant-authored fixtures, two development examples. |
| Final approved-label LoRA and grader comparison | HUMAN_INPUT_REQUIRED | Needs approved training and held-out labels, fixed model versions, and hosted access or approved local comparators. |
| Adaptive simulation and ablations | VERIFIED_COMPLETE | Historical reproduction and 15,552 extended policy runs. Wider evidence includes a prerequisite/coverage trade-off. |
| Teaching expert review and learner pilot | HUMAN_INPUT_REQUIRED | Review sheet and consent draft available. Approval and genuine judgments needed. |
| Submission deliverables | VERIFIED_COMPLETE | Local report, deck, demo, source and evidence bundle. Academic judgments and future research remain recorded above. |
