# Team Tasks

These are initial ownership areas; agree on API contracts together before parallel implementation. The pilot API and frontend now exist. Each change should include tests and a short pull request description.

## Krish — Question bank and GenAI evaluation

1. Review and expand the eight pilot questions in `backend/src/main/resources/data/questions.json` to cover 10–15 ML skills.
2. Define controlled misconception labels and a human-reviewed answer dataset.
3. Evaluate the prompted model gateway on representative correct, partial, incorrect, and adversarial answers. Lead Qwen3 LoRA assessment examples.

## Karishma — Learner model and adaptive selection

1. Expand and verify prerequisite relationships in `backend/src/main/resources/data/skills.json`.
2. Improve the pilot running-mean mastery estimate and document how confidence is calibrated.
3. Compare adaptive selection with random and fixed question orders. Add repeat questions and tests for low-mastery prerequisites.

## You — Frontend, teaching, and evaluation

1. Polish the React assessment flow and add a clear reassessment path after hints.
2. Build a durable storage/authentication design before collecting real learner responses.
3. Configure hosting and the model endpoint, then run reproducible prompted-versus-fine-tuned and adaptive-versus-baseline evaluations.

## Shared milestone

Freeze rubrics and a held-out test set before model tuning. Demonstrate two learners with different gaps receiving different follow-up questions and interventions. Review generated feedback together.
