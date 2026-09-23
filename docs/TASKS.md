# Team Tasks

These are initial ownership areas; agree on API contracts together before parallel implementation. Each change should include tests and a short pull request description.

## Krish — Question bank and GenAI evaluation

1. Expand `data/questions.json` into a reviewed bank spanning the initial ML skills and difficulty levels.
2. Define structured answer evaluation fields: correctness, demonstrated/missing skills, misconceptions, and confidence.
3. Implement provider-independent GenAI evaluation in Spring Boot, with validation and representative grading cases.

## Karishma — Learner model and adaptive selection

1. Complete the prerequisite graph in `data/skills.json`.
2. Implement learner state updates in Spring Boot: mastery, confidence, attempts, evidence, and misconceptions.
3. Implement the first selection rule using weakness, uncertainty, prerequisites, and repetition. Test against known learner profiles.

## You — Frontend, integration, teaching, and evaluation

1. Build the React/TypeScript learner flow and connect it to Spring Boot endpoints.
2. Implement targeted intervention choices and integrate generated hints or explanations through Krish's interface.
3. Configure the agreed hosting, then run reproducible comparisons against random and fixed selection. Report skill estimation error, question efficiency, learning gain, and misconception detection.

## Shared milestone

Demonstrate two learners with different gaps receiving different follow-up questions and interventions. Review question quality and LLM grading together before collecting results.
