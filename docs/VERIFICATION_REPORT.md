# AdaptiveGen verification report

## Application checks

- Maven baseline `mvn -B test`: 36 counted, 35 passed, zero failures and one opt-in hosted grader comparison skipped.
- Frontend `npm ci`, `npm run lint`, `npm run build`: passed. Local Vite proxy returned 200 from `/api/health`.
- Data `python dataset/scripts/validate_dataset.py`: 441 rows, no errors. Supplemental normalized audit flagged three same-question train/seen-test pairs for human review.
- `mvn -B '-DselectionBenchmark=true' verify`: 44 counted, 43 passed, zero failures and one opt-in gold grader comparison skipped. The extended simulation and the nine model gateway tests passed. The jar built successfully.
- `python -m pytest -q`: six passed. Research checks cover independent assignments, scoring anchors and caps, provisional data isolation, failure denominators, the lexical baseline and pilot aggregation.
- Public smoke: frontend HTTP 200, Render database health HTTP 200 and matching CORS allow-origin on retry. The first and a later Render request each timed out after 35 seconds. Production revision, authenticated inference and restart durability remain open.

## Experiments and model

- The release-independent 150-profile scripted selection benchmark reproduced 120/150 adaptive, 100/150 fixed and 94/150 seeded random. The extended run has 15,552 records. At budget 12 and added SD 0.12, recall was 23.39%, 62.31% and 57.04% respectively. Both comparison policies could ask items without prerequisites.
- The clean Qwen3-1.7B GPU run used four optimizer steps and produced an independently loadable LoRA. Peak allocated memory was 4,497.8 MiB. The base returned parseable JSON in 2/2 provisional cases. The adapter returned parseable JSON in 1/2. The second adapter output was fenced. The smoke evidence supplies no human-held-out accuracy estimate.
- Zero annotated rows, paired labels and gold labels. Agreement metrics are undefined. No learner study was run.
- Five direct local model probes produced two bare objects and three fenced objects. The three score-manipulation and format variants contained zero scores inside their fences. The controlled human-supervision misconception was identified in the unadorned case, scored 0.25. These exploratory cases do not represent a measured production robustness rate.

## Local rehearsal and data retention

The API completed two synthetic learners with real Qwen3 inference in 66.12 seconds. Both received a targeted hint and same-skill follow-up. Learner A's running ML Basics mastery moved from 0.50 to 0.75 and the grader omitted its controlled misconception label. Learner B cleared the foundation item, received a preprocessing misconception label on the next item, and reached 0.75 preprocessing mastery after the follow-up. Both users retained state and attempt counts after logout/login and a local H2/backend restart. Unauthenticated assessment and student access to admin routes received 401 and 403 respectively.

The 26.21 s Edge run passed registration, sign-out, login/resume, real grade-and-hint UI and 432 px viewport width. It also verified the local annotation interface score calculation, autosave, CSV export and backup restore. No browser script errors were recorded. Initial rehearsals exposed masked provider errors, IPv4 proxy resolution, mismatched local CORS, a reserved Windows port and registration-mode logout navigation. The fixes are exercised in the final runs. Hosted PostgreSQL remains independently unverified beyond its public database health check.

## Checks on distribution

The archive builder uses Git path inventory plus an explicit allowlist of deliverable evidence. Generated caches, dependency directories, local databases, virtual environments and credentials are excluded. The focused scan found no matching common provider-token or private-key patterns in source and no sensitive file paths in 13 commits. The package retains the scanner result for independent review.

The independent extraction verified file hashes and reran the backend and Python checks. The first extracted lint invocation inherited an ignore rule from the parent workspace. The package now lints the frontend's source and Vite configuration explicitly, which also makes the command usable in temporary or ignored extraction directories.
