# Model Requirements and Training Plan

## Current state

The Spring Boot gateway calls an OpenAI-compatible chat-completions API for answer grading and hints. It requires backend-only `MODEL_API_URL`, `MODEL_NAME`, and usually `MODEL_API_KEY`. No custom model has been trained. Karishma's `*.proposed.json` files contain a 15-skill graph, 33 questions, and 39 controlled misconception labels; they are review drafts and the live catalog remains the four-skill pilot. The question entries contain expected concepts, but not yet a signed-off scoring rubric or labelled learner answers.

## Model to build

Fine-tune a **Qwen3-1.7B** causal language model with a LoRA or 4-bit QLoRA adapter for two tagged tasks: `ASSESS` and `TEACH`. The base model and adapter are the team-owned generative artifact; Spring Boot remains responsible for learner state and selection. A prompted hosted model is the baseline and temporary serving path. Do not call a prompt-only gateway a trained model.

The assessment output must be JSON with a 0–1 rubric score, demonstrated and missing skill IDs, controlled misconception IDs, and short evidence. The teaching output must give a brief hint or correction linked to an approved concept. The backend must reject unknown IDs, invalid scores, missing fields, and empty or answer-revealing hints before updating state. Current misconception validation is **not implemented**; it is a release gate for the 15-skill catalog.

## Data requirements

1. Freeze the skill graph, question wording, expected concepts, score anchors (0, partial, 1), and misconception vocabulary with team review.
2. Collect 300–600 reviewed assessment responses and 150–300 reviewed teaching examples as initial targets. Cover correct, partially correct, wrong, ambiguous, and prompt-injection attempts. Store question ID, skill ID, answer, gold score, skill labels, misconception labels, evidence, reviewer, and rubric version. Remove personal data.
3. Reserve a held-out test split by **question family and misconception pattern**, before generating paraphrases or tuning. Keep a separate human double-labelled subset and record disagreements. Never train on final evaluation prompts.
4. Format examples as chat messages using the production prompt and exact JSON schema. Version the dataset, prompt, model revision, adapter configuration, seed, and train/test split.

## Training and evaluation

Use Python, Transformers, TRL `SFTTrainer`, PEFT, and optionally bitsandbytes 4-bit loading. Begin with a small pilot on available GPU hardware; measure peak VRAM and training time before choosing batch size, sequence length, and rank. Compare four frozen configurations on identical held-out cases: base model, prompted base model, hosted API baseline, and tuned adapter. Report JSON validity, score MAE, skill and misconception precision/recall/F1, teaching accuracy judged by reviewers, latency, and inference cost. Run the full assessment loop against random and fixed question order.

Promote the adapter only if it meets a pre-agreed quality gate: at least 98% valid JSON after one retry, no regression against the hosted baseline in rubric score MAE or critical misconception recall, and human-approved teaching accuracy. These are proposed gates for the team to ratify, not measured results.

## Serving

Keep the model on a separate inference service with an OpenAI-compatible API; do not load its weights into the small Java Render service. A free CPU Hugging Face Space can host a demonstration but sleeps and may be slow for 1.7B inference. Continuous custom-model availability needs measured capacity or a paid GPU endpoint. The app can keep using the hosted baseline until the tuned model passes evaluation.

References: [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B), [TRL with PEFT](https://huggingface.co/docs/trl/peft_integration), [PEFT quantization](https://huggingface.co/docs/peft/developer_guides/quantization).
