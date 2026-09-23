# Team Tasks

These are initial ownership areas; agree on API contracts together before parallel implementation. Each change should include tests and a short pull request description. The model plan is in [MODEL_ARCHITECTURE.md](MODEL_ARCHITECTURE.md).

## Krish — Question bank and GenAI evaluation

1. Expand `data/questions.json` into a reviewed bank spanning the initial ML skills and difficulty levels.
2. Define structured answer evaluation fields and human-reviewed training labels.
3. Implement provider-independent answer evaluation in Spring Boot, with validation and representative grading cases. Lead the prompted API baseline and Qwen3 LoRA assessment examples.

## Karishma — Learner model and adaptive selection

1. Complete the prerequisite graph in `data/skills.json`.
2. Implement learner state updates in Spring Boot: mastery, confidence, attempts, evidence, and misconceptions.
3. Implement the first selection rule using weakness, uncertainty, prerequisites, and repetition. Test against known learner profiles.

## You — Frontend, teaching, and evaluation

1. Build the React/TypeScript learner flow and connect it to Spring Boot endpoints.
2. Define teaching strategies and human-reviewed hint/explanation examples; integrate generated teaching through the model gateway.
3. Configure hosting, then run reproducible comparisons of prompted and fine-tuned models and of adaptive, random, and fixed selection. Report grading quality, question efficiency, learning gain, and latency.

## Shared milestone

Freeze the rubric and held-out test set before model tuning. Demonstrate two learners with different gaps receiving different follow-up questions and interventions. Review question quality and generated teaching together before collecting results.
