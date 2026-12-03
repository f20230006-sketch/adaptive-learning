# Unified team integration

The Spring application supports `rubrics-v1` (33 questions) and `expanded-v1` (63 questions). The 30 additions include six manually checked numerical items. All 33 original IDs, rubrics and allowed misconception mappings remain identical. During the unified classroom rehearsal, the application used the expanded catalogue, file-backed H2, the hybrid selector and original local Qwen3-1.7B. The hosted deployment remains a separate configuration.

The frozen corpus contains 441 candidate answers: 265 train, 48 development, 44 seen test and 84 unseen test. The team branch contains 461 rows. For 48 shared IDs the wording differs, and one of those also changes the recorded source field from human-edited to model-generated. Both exact snapshots are archived. The unified candidates preserve frozen text for shared IDs and add 20 dedicated length probes. There are 90 recorded human edits in the original corpus and 89 in the team snapshot. Recorded editing and independent scoring are distinct research activities. No independently adjudicated reference grade was available at freeze.

Three offline blind packets assign 250 decisions for 196 answers, including 54 duplicate reviews. All 48 development cases are blind. The paired calibration retains 17 matched cases from V4. The coordinator may release a separate assisted option for exact-version, unpaired cases outside development. Review mode and answer hash accompany each return. Draft suggestions, blind judgments and adjudications have separate records.

## Expanded development simulation

An additional 37,440 stationary policy-profile rows use the 63-item catalogue and three development seeds. At budget 12 and added score noise SD 0.12, 288 matched profiles per policy gave gap recall of 19.5% for original adaptive, 25.7% for strict fixed, 24.5% for strict random, 65.9% for hybrid, 71.9% for diagnostic fixed and 70.2% for diagnostic random. Hybrid MAE was 0.138 with no instructional bypasses. Removing diagnostic probes reduced recall to 29.6%, and omitting the early follow-up raised it to 71.4%. These stationary simulations measure gap discovery and estimation. The frozen 33-item results use a separate catalogue and seed set.

## Model calibration and robustness

Archived V4 evidence contains 17 identical synthetic development answers. Flash-Lite primary, its verifier, GPT-5 nano, local Gemma 4 and original Qwen accepted 16, 17, 13, 17 and 17 responses respectively. Flash-Lite primary and Gemma agreed exactly on scores in 13 of 16 jointly accepted cases. The two Flash-Lite passes agreed on 16 of 16 scores and 9 of 16 evidence spans. Such agreement measures consistency among models. The archive records earlier provider usage, and the unified release incurred no new paid calls.

The team cache preserves 461 machine drafts associated with the team text. There are 413 exact-version overlaps with the unified candidates, including the 20 length probes. The 48 remaining machine drafts require the team text for interpretation. The probes deliberately pair 10 short draft-correct answers (mean 24.9 words) with 10 long draft-wrong or misconception-bearing answers (means 116.7 and 119.9 words). Their intended strata establish a robustness design. They need independent ratings before computing length bias or adversarial inflation against human references.

Prompt-v2 adds optional model self-reported confidence. A real local trial gave a 0.75 grade and 0.90 confidence to a response that called the label an input. The explanation attributed reasoning absent from the response. Confidence remains experimental, and the standard mastery update uses the running mean. An opt-in rule can withhold updates below 0.60 self-reported confidence. This threshold has no empirical calibration result.

No new adapter was trained. The three historical LoRA runs remain evidence about synthetic supervision. The V4 question-disjoint eligibility audit found no frozen training rows once both held-out question-ID sets were excluded. Eight independent-question pilot drafts lacked approved semantic references and omitted all misconception labels. The unified training export requires explicitly adjudicated blind human train or development references.

## Teaching, demo and deployment

The app can return a hint, prerequisite lesson, misconception correction or application example. Diagnostic probes show grade feedback without model-generated teaching. The learner interface shows the source grade, before-and-after mastery, the reason for the chosen question and uncalibrated confidence when supplied. In the real teaching smoke test Qwen produced all four outputs. Its application example and prerequisite lesson revealed the feature-label distinction and reused the question’s rental context. Independent expert judgments and controlled learner outcomes remain open.

An automated browser rehearsal observed rubric scores of 0.50 and 1.00. The weaker response led to same-skill remediation, while the complete response advanced to supervised learning. The live weak-answer feedback took 11.7 seconds on the rehearsal machine. Both histories survived a backend restart. The earlier 42-second recording remains the classroom fallback. The Cloudflare frontend returned HTTP 200 in 0.84 seconds and the Render health request remained unverified after 12.02 seconds. The live backend model, authentication and database persistence require an authorized deployment check.

## Team contribution record

The contribution record draws on the project plan, release history, the two incoming commits and Krish’s December 3 handoff. It credits the team branch with the expanded question catalogue, confidence prompt, length probes, draft annotation cache and offline grader workflow. The verified local releases contribute the hybrid selector and comparisons, evidence validators, research archives and classroom fallback. Yuvaraj Nayak, Krish Khatri and Karishma Doshi are listed as project authors. Individual attribution for conflicting records and the final contribution statement require confirmation from all three authors.
