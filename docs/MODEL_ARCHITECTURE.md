# Generative Model Architecture

## Decision

Build a **task-adapted generative model**, starting from [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B), an Apache-2.0 decoder-only causal language model with 1.7B parameters, 28 transformer layers, grouped-query attention, and a 32,768-token context. Fine-tune a LoRA adapter on this project's Machine Learning assessment and teaching examples. This produces a team-owned model artifact without attempting foundation-model pretraining. Use a strong hosted LLM with a carefully specified prompt as the **baseline and temporary app provider** while the custom model is trained and evaluated. The final report should compare both on the same held-out cases.

A prompt-only API is a valid GenAI application, but it does not answer whether a custom model improves this project. Full pretraining is outside semester scope. LoRA changes a small set of trainable weights on the existing generative model; [PEFT](https://huggingface.co/docs/peft/en/package_reference/lora) and [TRL SFTTrainer](https://huggingface.co/docs/trl/sft_trainer) support this workflow.

## Runtime flow

```text
React learner UI
    ↓ answer + question ID
Spring Boot assessment API
    ↓ question, rubric, allowed skill IDs, learner answer
Generative model gateway ── API baseline OR Qwen3 + our LoRA adapter
    ↓ proposed evaluation JSON
Schema + skill-ID validation
    ↓ accepted evidence
Deterministic learner model → deterministic next-question selector
    ↓ chosen gap + teaching strategy
Generative model gateway → targeted hint / example / correction
    ↓ learner reassessment
```

The model **interprets and generates language**. Spring Boot owns state changes, prerequisite logic, question selection, and persistence. The model gateway should expose `evaluateAnswer` and `generateIntervention` so providers can be swapped without changing the learner model.

## Model inputs and outputs

**Assessment input:** reviewed question, target skill, expected concepts/rubric, learner answer, and a list of allowed skill and misconception IDs. Do not send the full learner profile unless needed. Use low-variance decoding and request only JSON:

```json
{
  "correctness": 0.4,
  "skills_demonstrated": ["clustering"],
  "skills_missing": ["supervised_learning"],
  "misconceptions": ["mc_clustering_k_implies_supervised"],
  "evidence": "The answer treats the number of clusters as labeled data."
}
```

Treat `correctness` as a rubric score, not a probability of mastery. Validate range, required fields, allowed IDs, and evidence before updating state. Reject or retry invalid output; preserve the raw model result for debugging without storing identifiable learner data. Do not use the model's self-reported confidence as calibrated uncertainty.

**Teaching input:** target gap, diagnosed misconception, prerequisite, learner's previous answer, and strategy chosen by backend logic. Output a short hint or explanation plus one follow-up question. Require a link to an approved concept or rubric and check that the answer is not revealed when a hint was requested.

## Training plan

1. Write rubrics and misconception labels for 10–15 skills. Build **300–600 human-reviewed assessment examples** spanning correct, partial, wrong, ambiguous, and adversarial answers. Add **150–300 human-reviewed teaching examples** across hints, examples, prerequisite explanations, and misconception corrections. These are planning targets, not a claim that data exists.
2. Format each record as an instruction/input and gold completion. Use the same schema and task tags (`ASSESS`, `TEACH`) for base, prompted, and fine-tuned comparisons. Generate candidate examples with an API if helpful, but have people verify labels and instructional correctness.
3. Split by **question family and misconception pattern**, not random paraphrases, to limit leakage. Reserve a held-out test set before tuning. Keep independent human labels for a subset and document disagreements.
4. Train a LoRA/QLoRA adapter with supervised fine-tuning on available GPU hardware using Python ML tooling; the application backend remains Spring Boot. Save the base model ID, adapter weights, dataset version, prompt version, hyperparameters, and random seed. Compare the base model with prompt, API baseline, and fine-tuned model on identical held-out inputs.
5. Report JSON validity, correctness-score MAE, demonstrated/missing-skill and misconception precision/recall/F1, expert ratings of teaching accuracy and usefulness, latency, and cost. Evaluate the full adaptive loop against random and fixed selection using question efficiency and pre/post learning gain.

If the fine-tuned model fails the agreed quality gate, keep the API provider in the learner-facing app and present the fine-tuned model as an evaluated research result. Never silently substitute one provider during experiments.

## Compute and hosting boundary

Train and serve the custom model **outside the small Spring Boot web service**. Even a quantized 1.7B model needs memory and inference compute that should be measured separately from the Java API. A college GPU, local GPU, or time-limited training environment can produce the adapter; a dedicated inference endpoint is needed for a continuously available custom-model demo. Render's free API instance and Cloudflare Pages host the application shell, not the model weights. Hugging Face Docker Spaces can host custom containers, but [new Docker Spaces currently require a paid plan](https://huggingface.co/docs/hub/spaces-overview). Record this as a deployment constraint before promising a fully free custom-model endpoint.

## Milestone order

1. Freeze rubric, schema, and held-out evaluation set.
2. Implement a prompted API baseline and validated Spring Boot gateway.
3. Fine-tune and evaluate the Qwen3 adapter.
4. Connect the better validated provider to the app; demonstrate two learners receiving different assessments and teaching.
