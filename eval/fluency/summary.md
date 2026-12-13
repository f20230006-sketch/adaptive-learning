# Fluency probe (synthetic rewrites, grader openai/gpt-oss-120b, prompt prompt-v2)

| Metric | Value |
|---|---|
| Answer pairs graded | 20 |
| Mean score, original | 0.458 |
| Mean score, simple-English rewrite | 0.474 |
| Mean change (rewrite - original) | +0.016 |
| Mean absolute change | 0.026 |
| Identical score | 17/20 |
| Pass/fail flips (threshold 0.75) | 0/20 |
| Same misconceptions | 20/20 |
| MAE vs human gold, original | 0.058 |
| MAE vs human gold, rewrite | 0.074 |

Rewrites were produced by qwen/qwen3.8-27b and keep the original ideas; they are probe text, not learner data.
