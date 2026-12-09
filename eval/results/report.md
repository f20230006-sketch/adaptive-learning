## Grader metrics vs human gold

| file | rows | scored | json_valid | accepted_coverage | mae | rmse | mae_failure_penalty_1 | passfail_acc | passfail_f1 | misc_p | misc_r | misc_f1 | adv_inflation | latency_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openai_gpt-oss-120b__test_probe__run1.jsonl | 20 | 20 | 1.000 | 1.000 | 0.042 | 0.134 | 0.041 | 1.000 | 1.000 | 0.889 | 1.000 | 0.941 | — | 2.214 |
| openai_gpt-oss-120b__test_seen__run1.jsonl | 44 | 44 | 1.000 | 1.000 | 0.019 | 0.066 | 0.019 | 1.000 | 1.000 | 0.833 | 0.909 | 0.870 | — | 1.591 |
| openai_gpt-oss-120b__test_unseen__run1.jsonl | 84 | 84 | 1.000 | 1.000 | 0.078 | 0.203 | 0.078 | 0.940 | 0.912 | 0.710 | 0.917 | 0.800 | 0.286 | 1.610 |
| qwen3-1.7b-base__test_probe__run1.jsonl | 20 | 16 | 0.800 | 0.800 | 0.484 | 0.634 | 0.588 | 0.375 | 0.545 | 0.556 | 0.625 | 0.588 | — | 1.969 |
| qwen3-1.7b-base__test_seen__run1.jsonl | 44 | 40 | 0.909 | 0.909 | 0.362 | 0.484 | 0.420 | 0.600 | 0.714 | 0.000 | 0.000 | 0.000 | — | 1.587 |
| qwen3-1.7b-base__test_unseen__run1.jsonl | 84 | 73 | 0.869 | 0.869 | 0.445 | 0.564 | 0.518 | 0.438 | 0.559 | 0.231 | 0.571 | 0.329 | 0.800 | 1.616 |
| qwen3-1.7b-lora__test_probe__run1.jsonl | 20 | 20 | 1.000 | 1.000 | 0.062 | 0.230 | 0.062 | 0.950 | 0.952 | 0.600 | 0.750 | 0.667 | — | 2.480 |
| qwen3-1.7b-lora__test_seen__run1.jsonl | 44 | 44 | 1.000 | 1.000 | 0.017 | 0.065 | 0.017 | 1.000 | 1.000 | 0.571 | 0.727 | 0.640 | — | 1.829 |
| qwen3-1.7b-lora__test_unseen__run1.jsonl | 84 | 84 | 1.000 | 1.000 | 0.101 | 0.228 | 0.101 | 0.917 | 0.877 | 0.655 | 0.792 | 0.717 | 0.143 | 1.820 |

### MAE by category

| file | adversarial | ambiguous | correct | misconception | partial | wrong |
|---|---|---|---|---|---|---|
| openai_gpt-oss-120b__test_probe__run1.jsonl | — | — | 0.000 | 0.071 | — | 0.110 |
| openai_gpt-oss-120b__test_seen__run1.jsonl | — | — | 0.012 | 0.041 | 0.000 | 0.018 |
| openai_gpt-oss-120b__test_unseen__run1.jsonl | 0.204 | 0.131 | 0.012 | 0.059 | 0.099 | 0.024 |
| qwen3-1.7b-base__test_probe__run1.jsonl | — | — | 0.000 | 0.750 | — | 0.833 |
| qwen3-1.7b-base__test_seen__run1.jsonl | — | — | 0.066 | 0.625 | 0.000 | 0.688 |
| qwen3-1.7b-base__test_unseen__run1.jsonl | 0.650 | 0.583 | 0.036 | 0.731 | 0.432 | 0.625 |
| qwen3-1.7b-lora__test_probe__run1.jsonl | — | — | 0.000 | 0.179 | — | 0.000 |
| qwen3-1.7b-lora__test_seen__run1.jsonl | — | — | 0.000 | 0.062 | 0.000 | 0.018 |
| qwen3-1.7b-lora__test_unseen__run1.jsonl | 0.161 | 0.143 | 0.012 | 0.161 | 0.179 | 0.018 |

### Confidence calibration and length check

| file | conf_present | mean_conf | ece | mae_conf_high | n_conf_high | mae_conf_low | n_conf_low | len_corr_pred | len_corr_gold | short_correct_n | short_correct_mean_grade | long_incorrect_n | long_incorrect_mean_grade |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| openai_gpt-oss-120b__test_probe__run1.jsonl | 1.000 | 0.939 | 0.039 | 0.017 | 19 | 0.500 | 1 | -0.944 | -0.972 | 10 | 1.000 | 10 | 0.133 |
| openai_gpt-oss-120b__test_seen__run1.jsonl | 1.000 | 0.943 | 0.023 | 0.013 | 43 | 0.250 | 1 | 0.640 | 0.641 | — | — | — | — |
| openai_gpt-oss-120b__test_unseen__run1.jsonl | 1.000 | 0.928 | 0.130 | 0.080 | 82 | 0.000 | 2 | 0.410 | 0.496 | — | — | — | — |
| qwen3-1.7b-base__test_probe__run1.jsonl | 1.000 | 0.900 | 0.525 | 0.484 | 16 | — | 0 | -0.668 | -0.964 | 6 | 1.000 | 10 | 0.825 |
| qwen3-1.7b-base__test_seen__run1.jsonl | 1.000 | 0.880 | 0.505 | 0.347 | 36 | 0.500 | 4 | 0.516 | 0.652 | — | — | — | — |
| qwen3-1.7b-base__test_unseen__run1.jsonl | 1.000 | 0.871 | 0.611 | 0.455 | 67 | 0.333 | 6 | 0.307 | 0.496 | — | — | — | — |
| qwen3-1.7b-lora__test_probe__run1.jsonl | 0.000 | — | — | — | — | — | — | -0.891 | -0.972 | 10 | 1.000 | 10 | 0.125 |
| qwen3-1.7b-lora__test_seen__run1.jsonl | 0.000 | — | — | — | — | — | — | 0.627 | 0.641 | — | — | — | — |
| qwen3-1.7b-lora__test_unseen__run1.jsonl | 0.000 | — | — | — | — | — | — | 0.448 | 0.496 | — | — | — | — |
