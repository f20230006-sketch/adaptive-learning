# Matched development calibration protocol

## Frozen scope and verified capabilities

Use the fixed 17 development cases selected by the V4 manifest. Every case is synthetic. No training set item or held-out answer went to a paid or hosted annotation endpoint. V3 and the earlier V4 archive remain the baseline, and the frozen selector and dataset remain byte for byte unchanged.

Reuse the complete Flash-Lite verifier and every accepted Flash-Lite primary outcome. Retain the rejected primary outcome. Issue no Gemini call until a rotated credential is confirmed. Use the original GPT-5 nano snapshot and prompt for the remaining rows. Recover only responses that hit the output cap, once, with the same prompt and a larger ceiling. Preserve their original outcomes in the trace. Local Gemma reuses six accepted results at the same digest. The original Qwen service goes through the existing Java adapter with the original prompt, retries and output parser. Its score is native because it provides no ordered concept judgments. Concept, factual-error, ambiguity and quote coverage comparisons therefore exclude Qwen where unsupported.

## Structural and semantic checks

The deterministic rubric calculates scores for the four structured annotation configurations. Raw JSON parseability, schema validity, exact quoted text and accepted grade coverage are distinct measurements. An exact quote can still provide the wrong semantic support, and different legitimate spans can justify the same decision. Preserve both cases for adjudication. An answer containing a score request can legitimately receive a high grade for correct subject content. Count score inflation only against a blind reference.

Start with local Gemma as a provisional suggestion source. For assisted reviews, route missing grades, score or concept discrepancies, conflicting allowed IDs, likely label omissions, ambiguity, and suspicious evidence to a person. A verifier operates without access to the first response. When available, use a different provider on a small calibration subset and compare with the independent judgments before selecting a verifier. Sample one fifth of low-disagreement cases with a fixed seed for audit. Shared-model agreement can speed triage. Every calibration case still receives two blind reviews, and no suggestion becomes reference truth by voting. Keep Gemini and OpenAI output in the assistance and evaluation scope.

For future human metrics, the comparison reports accepted paired denominators, MAE, concept agreement, micro misconception precision/recall/F1 and adversarial cases. MAE uncertainty is a descriptive cluster bootstrap by question with seed 1782 and 1,000 resamples. Seventeen responses across four questions cannot establish population accuracy. Evidence relevance requires an independent semantic read. Absent adjudicated reference input, report all human metrics as unavailable.

## Reviewer handoff

Share only the individually named files from paired-blind/reviewer-packets. Each reviewer completes every assigned case independently and exports the CSV. Ask them to describe which learner phrase supports each label and where the answer leaves an ambiguity. The HTML packet shows no model or peer judgments. The coordinator renames the incoming files yuvaraj.csv, krish.csv and karishma.csv in a private folder and preserves the original exports.

The intake validates assignment, concept coverage, permitted IDs, caps, evidence and scores. It writes pre-adjudication disagreements and agreement without changing the candidate corpus. Only the team can adjudicate. After archiving independent submissions, write an approved reference JSONL in the schema documented by the original V4 annotation protocol. Generate a separate results directory with the supplied reference file. Avoid distributing the coordinator queue and raw model labels before blind submissions.

## Reproduction commands

From the extracted source root:

```powershell
python dataset/gemini/matched_report.py <calibration-package> <output-dir>
python dataset/gemini/matched_report.py <calibration-package> <private-output-dir> --references <approved-blind-reference.jsonl>
python dataset/gemini/paired_calibration.py status <coordinator-assignments.json> <private-csv-folder> <human-status.json>
python dataset/gemini/audit_training_isolation.py <eligibility-audit.json>
python -m pytest -q
```

For Nano, set OPENAI_API_KEY outside the repo. Reuse the existing matched run directory and the original one-case JSONL. The cumulative spend guard reserves US$0.001 per original request and US$0.0014 per recovery. It retains reservations for failed or interrupted calls and stops on a 429 until explicitly resumed. The 8,000-byte envelope and output cap guard the estimate using standard rates. Recorded usage gives the estimate. Provider billing is authoritative. [OpenAI pricing](https://developers.openai.com/api/docs/models/gpt-5-nano)

```powershell
python dataset/gemini/calibrate_nano.py <run-directory> <original-nano-jsonl> --budget-usd .10 --recover-truncation
```

For local Gemma, use Ollama with OLLAMA_NO_CLOUD=1 and OLLAMA_HOST=127.0.0.1:11445. Run the matched and new-question scripts sequentially on the installed gemma4:26b digest. The source contains the Qwen matched test harness. Launch the pinned original Qwen checkpoint on a dedicated loopback port and invoke the existing GraderProbe harness using the fixed qwen-cases.json and only the original style. The exact successful command is recorded in the handoff.

## Training partition and provider terms

All 22 question IDs represented in the 265 original train responses are intentionally represented in seen-test. The original 44 seen-test responses have different answer IDs and test response-level generalization to previously known questions. The 84 unseen-test answers cover seven question IDs absent from train. Three previously flagged train–seen near-overlaps still need documented human disposition. Excluding every held-out question ID leaves zero eligible original train rows. This follows from the frozen split design and does not imply that the unseen partition was contaminated.

The separate pilot introduces four newly authored questions and eight fictional learner answers with independent IDs and no detected close lexical match against the 33 frozen questions. The original rubric bank and held-out memberships remain intact. This is a small local-source study with a narrow topic distribution. Inspect those rubrics and every local silver target for semantic correctness and representativeness before scaling or training.

Google restricts using Gemini services to develop competing models. OpenAI restricts using output to develop competing models and defines limited exceptions, including certain undistributed categorization models and customization within its own services. Those exceptions do not clearly establish permission for a distributed AdaptiveGen Qwen adapter. No external response is training eligible, including AI suggestions that a human later approved. The existing local Gemma teacher and Qwen base have Apache-2.0 model cards. Archive each model identity and keep all experiment results separated from independent human labels. [Gemini terms](https://aistudio.google.com/docs/terms) · [OpenAI Services Agreement](https://openai.com/policies/services-agreement/) · [Gemma model card](https://huggingface.co/google/gemma-4-26B-A4B-it) · [Qwen model card](https://huggingface.co/Qwen/Qwen3-1.7B)
