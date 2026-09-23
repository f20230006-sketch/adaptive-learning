# Architecture

The planned loop is `question bank → assessment → structured GenAI evaluation → learner model → adaptive selection or teaching → reassessment`.

- **Frontend:** React and TypeScript in `frontend/`, built with Vite. It calls the API through the local Vite proxy or a configured production URL.
- **API:** Spring Boot in `backend/`. Controllers handle HTTP; future services will own assessment, model updates, selection, and teaching.
- **Data:** `data/skills.json` defines ML concepts and prerequisites; `data/questions.json` holds reviewed questions.
- **GenAI evaluation:** convert free-form answers to validated correctness, demonstrated/missing skills, misconceptions, and confidence. Keep provider calls behind one interface.
- **Learner model and adaptive engine:** update evidence and mastery, then choose questions using weakness, uncertainty, prerequisites, and repetition.
- **Teaching:** choose a hint, example, prerequisite explanation, or misconception correction, then reassess.

The current code is only a scaffold. Keep deterministic decisions testable without an LLM API call. Hosting options and configuration are in [HOSTING.md](HOSTING.md).
