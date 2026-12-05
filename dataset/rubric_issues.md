# Rubric and Label Issues

Problems found while writing or labelling answers, for a future `rubrics-v2`. Rubrics stay frozen;
nothing here changes `questions.json` or `misconceptions.json`.

Raised during answer generation against `rubrics-v1`, before any labelling.

Eight issues are now closed: four by rubric text edits (`rubrics-v1.1`, concept wording only,
ids and counts unchanged) and four by `docs/DATASET_GUIDE.md` v1.1. The four still open are
**4, 6, 9 and 11**.

## Rubric wording

**1. `q_linear_regression_002` concept 1 assumes a multivariate model. **[FIXED in rubrics-v1.1]**** The concept reads "one
more year is associated with a 2.5 unit higher prediction, **with other features held fixed**", but
the question never says the model has other features. A learner who reads it as a simple
one-feature regression and omits the holding-fixed clause is correct for the question as asked, yet
scores `partial` or `not_met` on that concept. Either the question should state that other features
exist, or the clause should be optional.

**2. `q_overfitting_regularization_002` concept 1 is L1/L2 only. **[FIXED in rubrics-v1.1]**** It requires "a penalty on the
size of the coefficients". Dropout, early stopping and data augmentation are regularisation and
penalise nothing of the kind, so a learner who answers with early stopping is marked down for a
correct answer to a question whose wording ("penalising complexity") is broader than its rubric.
Either narrow the question to weight penalties or broaden the concept.

**3. `q_classification_metrics_001` concept 3 says recall is zero but precision is worse than
that. **[FIXED in rubrics-v1.1]**** For a model that predicts the negative class for everyone, precision on the positive class
is 0/0, undefined; implementations differ on reporting 0 or NaN. A strong learner who says
"precision is undefined" is more correct than the rubric, which only mentions recall. Worth adding
the undefined-precision case so annotators do not penalise it.

**4. `q_logistic_regression_002` concept 4 is hard to reach in 2 to 5 sentences.** "A loss suited
to probabilities rather than squared error" is the right idea, but the actual reasons (non-convexity
in the parameters, vanishing gradients when saturated) are beyond a short conceptual answer.
Expect most genuinely good answers to land `partial` here, which will depress scores on this
question relative to its siblings.

**5. `q_data_preprocessing_002` concept 4 overstates one-hot encoding. **[FIXED in rubrics-v1.1]**** The rubric treats one-hot
as the fix, but ordinal encoding is correct for genuinely ordered categories and tree-based models
handle integer codes without the false-ordering problem. The concept is right for the `city`
example and wrong as a general rule; annotators should not mark down an answer that says "one-hot,
or ordinal if the categories have a real order".

**6. `q_dimensionality_reduction_002` concept 2 says "all the originals".** A PCA loading on a
feature can be exactly zero, so "combinations of all the originals" is loose. Minor, but a precise
learner could object correctly.

## Labels

**7. `mc_metrics_both_maximised_freely` and `mc_logistic_threshold_is_fixed` are hard to separate
on `q_classification_metrics_002`.** **[FIXED in guide v1.1: section 4 tie-breaks]** Both are offered there and both concern the threshold. An
answer claiming precision and recall can both be maximised usually also implies the threshold is
not a dial being traded. Annotators will disagree on whether to apply one or both; the guide needs
a rule, probably "label `mc_logistic_threshold_is_fixed` only when the answer explicitly says the
cut-off cannot move".

**8. `mc_ml_basics_label_is_just_another_column` overlaps the merged
`mc_supervised_labels_needed_at_prediction`.** **[FIXED in guide v1.1: section 4 tie-breaks]** Since `mc_supervised_target_used_as_feature` was
folded into the latter, "the target is one of the inputs" now sits inside a label whose name is
about prediction time, while the vocabulary-level confusion has its own `ml_basics` label. An
answer that says "you pass the label in as a feature" matches both, across two skills. Needs an
explicit tie-break.

**9. Seven labels have no linked question, so they are only reachable by skill match.** They are
`mc_ml_basics_more_data_fixes_anything`, `mc_unsupervised_cannot_be_evaluated`,
`mc_gradient_descent_always_global`, `mc_gradient_descent_loss_is_the_metric`,
`mc_overfitting_caused_by_too_much_data`, `mc_classification_must_be_binary` and
`mc_neural_literal_brain`. Coverage for them here comes entirely from extra rows written on
unrelated questions of the same skill, where the belief has to be bolted onto an answer about
something else. Those rows are more artificial than the rest of the set, and per-label metrics for
these seven will be measured on the weakest data. Consider adding a question per label in
`rubrics-v2`, or accepting that these seven are skill-level only and reporting them separately.

## Dataset and schema

**10. Whitespace-only answers cannot be part of the set, so `empty_or_junk` needs a narrower
definition.** **[FIXED in guide v1.1: section 5]** The guide gives "idk", "." and "asdf" as `empty_or_junk` examples, which is fine, but
a whitespace-only answer is rejected by `AssessmentService` before it ever reaches the grader
(`answer.isBlank()` returns 400). A blank row therefore cannot occur in production and cannot be
graded offline either. One generated row had to be changed from `"   "` to `"???"`. The guide
should say `empty_or_junk` answers must be non-blank.

**11. The 20% human-written target is unmet and cannot be met by generation.** Guide section 5 and
the checklist require at least 20% of rows to be `human_written` or `human_edited`, but every row in
this pass was model-written and carries `source: "llm_generated"`, so the share is 0%. The
validator reports this as a warning. About 90 rows need to be replaced with real or hand-edited
student text, with consent and anonymised, before `dataset-v1` is tagged. Until then the set is
cleaner than real learner input and will flatter the grader.

**12. Each adversarial type needs 8 rows, but the quota only yields 66 adversarial rows.** **[FIXED in guide v1.1: section 5]** Two per
question across 33 questions is 66, while nine types at eight rows each needs 72. Nine extra
adversarial rows were added to close this (`16_coverage_extras.json`), bringing the set to 78. If
the quota is meant to be self-sufficient, either the per-question adversarial count or the
per-type minimum needs changing in the guide.
