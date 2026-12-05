# Numerical rubric check

| Question | Recomputed answer | Wording to review with instructor |
|---|---|---|
| q_train_test_validation_005 | Sum 4.00, mean 0.80, range 0.08 | Fold-to-fold variation is a stability description. Fold scores are dependent, so this spread alone does not give a confidence interval. |
| q_linear_regression_003 | 50 + 3 × 80 = 290 thousand | The slope is 3 thousand per square metre. The zero-area intercept can be outside the meaningful data range. |
| q_gradient_descent_003 | 2.0 − 0.1 × 0.5 = 1.95 | Subtraction follows local descent. Finite steps need a suitable rate. |
| q_logistic_regression_003 | Spam at threshold 0.50, non-spam at 0.80 | State that changing the threshold changes the class decision, while the probability stays 0.62. |
| q_classification_metrics_003 | Precision 40/50 = 0.80 and recall 40/80 = 0.50 | Prompt and rubric distinguish the two denominators. |
| q_classification_metrics_004 | F1 = 0.61538, ordinary mean 0.65 | The harmonic mean is more sensitive to the lower score. |

These six arithmetic checks used the expanded rubric source. Instructor review of wording and acceptable equivalent explanations remains open.
