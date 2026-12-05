# AdaptiveGen V4 annotation protocol

## Evidence and labels

The immutable rubrics-v1 corpus contains 441 answers. Split counts are 265 train, 48 development, 44 seen-question test and 84 unseen-question test. The 15-skill catalogue contains 33 questions and 38 controlled misconceptions. Original answer IDs, provenance, reviewer assignments and rubrics retain their V3 hashes. The V4 sidecar never writes labels or gold into that corpus.

| Record | Who can contribute | Intended use |
| --- | --- | --- |
| Gemini silver suggestion | Gemini plus local validators | Annotation assistance and exploratory evaluation |
| AI-assisted human approval | Named reviewer who can see AI suggestions | Training-partition workflow audit when independently eligible |
| Blind human label | Named reviewer who sees the question, answer and rubric | Independent comparison and adjudication |
| Adjudicated reference | Coordinator approval after independent review | Calibration or frozen evaluation for the named partition only |

The original full-gold claims remain conditional on the V3 freeze. A reduced-workload study would begin with 176 distinct blind primary judgments across development and both held-out splits, rather than assigning full human primary review for 441 rows. It replaces the other 265 primary reads with scoped audit and adjudication where eligible. This is an estimate of initial assignment count. Actual reviewer time and correction rates are pending. Retain pre-adjudication coverage, disagreement and acceptance counts and report each approved subset separately.

## Free API and limits

As checked on 3 December 2026, the supplied Google project showed Free tier in Google AI Studio. Its read-only model listing returned 28 models, including Gemini 3.8 Flash and Gemini 3.5 Flash-Lite. Both are listed as free for standard input and output on Free projects. Verify the applicable project plan again before future generation. Free-tier inputs can be used by Google to improve products and may be seen by their reviewers. Use screened generated ML answers only. No human-edited responses, live learner data, hidden targets, reference annotations or test rows enter the outbound pipeline. Use an environment variable for the key.

Google restricts use of the services to develop competing models, and the terms do not explicitly clear the proposed specialized LoRA supervision in this context. V4 treats Gemini results as assistance and evaluation only. The silver export marks each row training_eligible=false. It supplies no training-target exporter. The local candidate is Gemma 4 26B A4B under Apache 2.0.

Official sources checked: [Gemini terms](https://aistudio.google.com/docs/terms), [pricing](https://aistudio.google.com/docs/pricing), [structured output](https://aistudio.google.com/docs/structured-output), [3.8 reasoning controls](https://aistudio.google.com/docs/whats-new-gemini-3.8), and [Gemma model card and license](https://huggingface.co/google/gemma-4-26B-A4B-it).

## Calibration and reference approval

The fixed development sample has 17 screened synthetic responses across all six draft categories and four questions. The random seed is 20261203. Draft strata select cases and never enter the model prompts or blind packets. One ambiguity category has only two eligible examples. The other strata contribute three each. Keep the Silver and Raw Results directories coordinator-only until the blind reference judgments are sealed.

1. Give reviewers their matching file from Blind Calibration. Open it in Edge or Chrome. Complete the concept statuses, controlled IDs, cap and evidence. Back up progress and export completed CSV.
2. Archive returns privately. Match the existing V3 primary assignment. Run the V3 reviewer importer on a private copy with `--dry-run` before importing. Use a second independent reader for an unresolved calibration case. Decide the final score and labels before reviewing the AI traces.
3. Create private calibration-references.jsonl from those decisions. Each row has `answer_id`, `provenance` equal to `adjudicated-blind-human`, `approved_by`, `concept_coverage` (ordered statuses), `cap` (V3 rubric name), `correctness`, and `misconceptions` (controlled ID array). Keep human evidence and adjudication notes private. Record reference counts, acceptance coverage and metrics before changing prompts.
4. Audit with the reference file. Compare MAE, concept agreement and micro precision, recall and F1 against those independent decisions. A null metric means the observed sample does not define it. Inspect factual claims and quote attribution separately, including regression responses mixing correct content with injected scoring instructions.
5. Generate an assisted packet only after each included development reference is sealed. Reviewers see the original AI suggestion, its quotes, deterministic score and flagged differences. Reviewer final decisions export to a separate JSONL. Audit correction rates separately from agreement.

The primary and verifier calls are fresh requests. The verifier sees the same candidate and rubric plus a different role prompt, without the first response. The completed pilot used the same Flash-Lite model for both prompts after 3.8 returned 503. This shared-model agreement is a diagnostic, with correlated biases and no human reference standard. Quote matching establishes the source of text. Review whether the quote actually supports the judgment.

## Reproduce from source

From the extracted V4 source root:

```powershell
python -m pip install -r dataset/gemini/requirements.txt
python dataset/gemini/annotate_gemini.py discover model-discovery.json
python dataset/gemini/annotate_gemini.py prepare calibration-plan.json
python dataset/gemini/review_packets.py blind blind-calibration <V3-assignments.csv>
```

The prepared plan lists approved candidate IDs and an outbound screen record. Screen every selected answer locally and record the approval fields before using it. The completed plan is in the evidence package. Pass the run directory and optional V3 supervision audit path to regenerate results without network calls:

```powershell
python dataset/gemini/audit_run.py <run-directory> <derived-output-directory> --references <private-approved-reference.jsonl>
python dataset/gemini/review_packets.py assisted <new-output.html> <silver-labels.jsonl> <review-queue.json> --reviewer <reviewer-id> --references <private-approved-reference.jsonl>
python dataset/gemini/audit_run.py <run-directory> <derived-output-directory> --assisted-decisions <private-assisted-output.jsonl>
```

Use the same run path and plan to resume. The cap is cumulative and includes failed transport attempts. To extend a stopped run, set an explicit higher cumulative cap and larger case limit. Inspect a 429 before using `--resume-after-rate-limit`. A three-response 503 circuit stop avoids repeatedly calling an overloaded model. An interrupted run may leave a .writer.lock. Confirm the recorded PID is gone before removing that specific lock. A cut-off JSONL tail is discarded on resume. The SDK does not retry independently.

```powershell
python dataset/gemini/annotate_gemini.py run <approved-plan.json> <run-directory> --confirm-free-project --model gemini-3.5-flash-lite --reviewer-model gemini-3.5-flash-lite --limit 17 --max-requests 34 --delay 7
```

Training-partition annotation assistance is blocked until the coordinator signs the full calibration. A private approval record needs the dataset hash, full blind_reference_ids, approved_by and decision `approve annotation assistance`. No Gemini or OpenAI target is eligible for the training pipeline. Local development feasibility uses one installed model with cloud disabled and a loopback-only Ollama endpoint:

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11445'
$env:OLLAMA_NO_CLOUD = '1'
ollama serve
# In a separate shell
python dataset/gemini/local_teacher_pilot.py <new-local-run> --limit 6
```

## Training and held-out scoring

The frozen split design intentionally has seen-question overlap. A strict ban on training targets for any question ID present in either test partition leaves zero eligible questions from the current train split. Training therefore needs a separately approved versioned protocol. If the team's intended rule permits shared seen-question IDs with strictly isolated answers, document that distinction, resolve the three cross-split overlap flags, and never use unseen-test question IDs or any held-out answers as training inputs. If every held-out question ID must be exclusive, collect new disjoint training material. Never change the V3 split labels to fit the experiment.

Once legal provenance and human-approved calibration quality are in place, export reviewed local-train and development labels separately. Use the V3 Qwen LoRA procedure and select on development only. Freeze model and prompt identifiers before scoring. Compare original prompted Qwen, V2 synthetic adapter, eligible new local teacher adapter, Gemini assistance as an external grader only on authorized separate data and the lexical baseline. Independent evaluation uses blind human references, separately by seen/unseen, with V3 acceptance and failure-penalty rules. Freeze the membership and configurations before opening outputs. This pilot neither updates the production grader nor changes the selector.
