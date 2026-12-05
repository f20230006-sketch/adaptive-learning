# AdaptiveGen evaluation protocol

Protocol recorded 2 December 2026. The archived input remains a draft candidate for dataset-v1. Hash the approved dataset and rubrics before starting the held-out comparisons. Keep this plan with any versioned amendment.

| Question | Hypothesis and test |
| --- | --- |
| Can rubric-conditioned generation grade ML free responses? | On the same human-approved seen and unseen answers, compare the hosted prompt-v1 grader, Qwen3-1.7B at revision 70d244cc86ccca08cf5af4e1e306ecf908b1ad5e, its approved-label LoRA adapter, and a transparent rubric-term baseline. |
| Does adaption improve discovery under a limited budget? | Compare the production adaptive selector with fixed and random order on identical stationary simulated profiles, budgets and response-noise schedules. |
| Does targeted teaching support learning? | Measure rubric-scored pre/post changes on distinct equivalent forms. Include a comparable practice condition and obtain instructor approval and learner consent first. |

Use only train for fitting. Dev is for prompt or hyperparameter decisions and repeatability checks. Keep test_seen and test_unseen distinct. Pin hosted model and decoding configuration when available. Record prompt-v1, rubrics-v1, dataset digest and seed 20261125. Compare LoRA rank 8 and 16 only on development data if approved-label training is available. Keep rank 8 for the engineering smoke run. Use lower dev MAE as the tie-break after valid-prediction rate and pass F1. Report anytime resource or provider failures change a planned run.

Record first-pass JSON, first-pass schema, final valid rate, failure counts, pass accuracy and F1, conditional score MAE/RMSE and all-case error with failures assigned maximal error. Report micro/macro misconception F1, skill set metrics, adversarial inflation, latency distributions and available usage. When reporting uncertainty, bootstrap at the question level to respect shared rubrics. Report sample sizes and category/skill support. Promote a tuned grader only if its held-out validity is at least the hosted baseline on both sets, neither split has worse MAE, and at least one improves. Human-review any meaningful regression in misconception precision or score inflation before considering release.

Smoke fixtures are assistant-authored and separate from the dataset. They exercise formatting, backpropagation and independent loading. Keep their results exploratory and do not use them for held-out model selection. Record teaching rubric judgments and pilot outcomes separately from simulated detection and model scoring.
