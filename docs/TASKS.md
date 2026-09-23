# Team Tasks

Use these as initial ownership areas. Each person should document interfaces and add tests for their work; review changes across module boundaries together.

## Krish — Assessment and GenAI evaluation

1. Expand `data/questions.json` into a reviewed bank across the initial ML skills and difficulty levels.
2. Define a structured evaluation schema for correctness, skills demonstrated/missing, misconceptions, and confidence.
3. Implement answer evaluation with an LLM provider interface and validation. Add representative correct, partial, incorrect, and malformed-output cases.

## Karishma — Learner model and adaptive engine

1. Complete the skill graph in `data/skills.json`, including prerequisite links.
2. Implement learner state updates from validated evidence: mastery, confidence, attempts, and misconceptions.
3. Implement the first question-selection score using weakness, uncertainty, prerequisites, and repetition. Test it against known learner profiles.

## You — Integration, teaching, and evaluation

1. Connect the API and Streamlit interface into the assess → teach → reassess loop.
2. Implement targeted intervention choices and integrate generated explanations or hints through the GenAI interface.
3. Create reproducible evaluation runs comparing adaptive, random, and fixed selection; report skill estimation error, question efficiency, learning gain, and misconception detection.

## Shared milestone

Demonstrate two learners with different gaps receiving different follow-up questions and interventions. Review question quality and LLM grading together before collecting results.
