# AdaptiveGen

Yuvaraj, Krish, and Karishma · 25 November 2026

## Research question

Can an adaptive assessment identify gaps in Machine Learning fundamentals with fewer questions, and can feedback targeted to those gaps improve a learner’s subsequent performance?

## System

AdaptiveGen presents free-response questions from a bank spanning 15 skills. The assessment uses a prerequisite graph and a running mastery estimate to select the next question. An OpenAI-compatible model grades each answer against its rubric, proposes allowed misconception labels, and generates a short hint for scores below 0.75. The API validates the grade before changing learner state. A React dashboard displays feedback and progress. Spring Boot manages accounts and assessment state, with PostgreSQL configured for deployment.

## Dataset

The draft dataset contains 441 responses across 33 questions and 38 misconception labels. It includes 265 training, 48 development, 44 seen-question test, and 84 unseen-question test responses. Ninety answers (20.4%) have human edits. All responses still need independent annotation and final gold labels. Misconception coverage based on generation targets describes the dataset design. Empirical coverage will be calculated from adjudicated labels.

## Selection simulation

Each policy was evaluated on 150 simulated profiles, ten per skill, with one gap per profile. The scripted grader returns 0.25 for a response targeting that gap and 1.0 otherwise. Each policy has a budget of 12 distinct questions. Fixed order sorts by difficulty and question ID, random order shuffles the bank with a recorded seed, and adaptive selection uses the application's prerequisite checks and ranking. A missed gap is scored as 13 questions in the detection-cost calculation.

| Selection | Gaps detected | Mean penalized questions to detect a gap | Mastery MAE |
| --- | ---: | ---: | ---: |
| Adaptive | 120/150 | 7.800 | 0.159 |
| Fixed | 100/150 | 9.067 | 0.161 |
| Seeded random | 94/150 | 8.640 | 0.176 |

Adaptive selection detected the most scripted gaps within this budget. The adaptive policy applies prerequisite gating, whereas the comparison orders traverse the full bank. Profiles have one stationary gap, scores are deterministic, and the simulation has no teaching effect. The results therefore address gap detection in this setup. Measuring learning gain requires learner pre/post observations.

## Grader and learner evaluation

The offline evaluator uses the application’s grading prompt and response validation. Once gold labels are available, compare the prompted grader and a trained Qwen3 LoRA adapter on identical held-out cases. Report valid prediction rate, score error, pass/fail accuracy, misconception precision and recall, and latency. The adapter, gold-label agreement, held-out results, and learner study are pending.

On 25 November the hosted sign-in page loaded and the Render health endpoint returned `{"status":"ok"}`. A local stub-model test checks the hint, same-skill follow-up, and mastery update. The signed-in hosted assessment and retention of learner progress after restart still need verification.

## Reproduction

See the repository README for the local setup and commands to run the selection simulation and offline grader evaluation. From the repository root, use `python dataset/scripts/validate_dataset.py` to check the assessment dataset.
