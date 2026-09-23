# Architecture

The planned loop is `question bank → assessment → structured GenAI evaluation → learner model → adaptive selection or teaching → reassessment`.

- **Frontend:** React and TypeScript in `frontend/`, built with Vite. It calls the API through the local Vite proxy or a configured production URL.
- **API:** Spring Boot in `backend/`. Controllers handle HTTP; future services will own assessment, model updates, selection, and teaching.
- **Data:** `data/skills.json` defines ML concepts and prerequisites; `data/questions.json` holds reviewed questions.
- **Generative model gateway:** a prompted API baseline and a fine-tuned Qwen3-1.7B LoRA model share evaluation and teaching contracts. Validate generated evidence before use.
- **Learner model and adaptive engine:** deterministically update mastery and choose questions using weakness, uncertainty, prerequisites, and repetition.
- **Teaching:** backend logic selects a hint, example, prerequisite explanation, or misconception correction; the generative model writes it, then the learner is reassessed.

The current code is only a scaffold. Keep deterministic decisions testable without a model endpoint. See [MODEL_ARCHITECTURE.md](MODEL_ARCHITECTURE.md) for training, contracts, and evaluation, and [HOSTING.md](HOSTING.md) for deployment constraints.
