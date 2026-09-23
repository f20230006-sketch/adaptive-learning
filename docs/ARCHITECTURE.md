# Architecture

The planned flow is `question bank → assessment → structured GenAI evaluation → learner model → adaptive selection or teaching → reassessment`.

- **Question bank and skill graph:** reviewed ML concepts, prerequisites, questions, and expected concepts in `data/`.
- **GenAI evaluation:** interpret free-form answers into validated correctness, demonstrated/missing skills, misconceptions, and confidence. Keep provider calls behind one interface.
- **Learner model:** update mastery, confidence, attempts, and evidence from validated evaluations.
- **Adaptive engine:** select questions using weakness, uncertainty, prerequisites, and repetition. Start with a simple documented score.
- **Teaching:** choose a hint, example, misconception correction, or prerequisite explanation, then reassess.
- **API and UI:** FastAPI in `backend/app/`; Streamlit in `frontend/`.

The current code is only a scaffold. Add modules as each milestone lands. Keep deterministic decisions testable without an LLM API call.
