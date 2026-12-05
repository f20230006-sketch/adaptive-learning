# Architecture

The planned loop is `question bank → assessment → structured GenAI evaluation → learner model → adaptive selection or teaching → reassessment`.

- **Frontend:** React and TypeScript in `frontend/`. It requests a question, submits a free-form answer, and displays feedback and estimates.
- **API:** Spring Boot in `backend/`. The assessment controller returns questions without grading rubrics.
- **Catalog:** `backend/src/main/resources/data/skills.json` defines concepts and prerequisites; `questions.json` contains eight pilot questions and expected concepts.
- **Generative model gateway:** a configurable OpenAI-compatible chat endpoint grades the answer and generates a hint when the score is below 0.75. The future fine-tuned Qwen3 adapter should use the same contract.
- **Learner model:** the backend validates model output, updates only the question's target skill, and tracks mastery, uncertainty, and attempts.
- **Adaptive engine:** it first selects an unanswered question on the same skill after mastery below 0.75, then scores other unanswered questions by weakness, uncertainty, first assessment, and difficulty; prerequisite skills must reach 0.6 mastery.

Assessment state is returned to the browser and sent back with each answer. This avoids relying on Render's ephemeral filesystem for the pilot, but it is not durable or tamper-proof. Add authenticated server-side persistence before real learners or formal studies. The current estimate is a simple running mean of rubric scores, not a calibrated probability of mastery.

See [MODEL_ARCHITECTURE.md](MODEL_ARCHITECTURE.md) for training and evaluation and [HOSTING.md](HOSTING.md) for deployment constraints.
