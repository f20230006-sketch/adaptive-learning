# Learner study materials

## Instructor review

Obtain explicit approval for recruitment, consent, model provider disclosure, storage and retention. Use the untouched pilot CSV until approval and consent. Rehearsal accounts and synthetic inputs are engineering evidence.

## Participant information and consent draft

This study explores how two ways of giving feedback affect short Machine Learning exercises. Participation is voluntary and should take about 12–15 minutes. Your decision has no effect on grades or course access. You will answer a short pre-test, view feedback and answer an equivalent post-test. A local or hosted model may process your free-text response according to the approved study setup. Please omit names, identifiers and personal information from answers. The team will record scores, a random participant code, timings and optional feedback. The instructor must confirm the storage location, deletion date, model provider and withdrawal contact before this form is distributed.

Consent statement for approval. I understand the purpose, activities and expected time. I know that participation is voluntary. I agree to the use of de-identified responses and scores for this course project. I have been told how to withdraw and whom to contact.

## Procedure and scoring

- Randomly assign participants to targeted feedback or fixed rubric-based feedback with the same practice item and time limit. Counterbalance A/B order within each condition.
- Use form A on why training accuracy can mislead. Use form B on a new scenario about judging performance after model tuning. Have instructors check that both forms require comparable concepts and scoring anchors before use.
- Use a distinct practice item on the same skill between forms, with either a targeted or fixed hint. Do not show the answer key until after the post-test.
- Have reviewers apply frozen scoring anchors while blind to condition and test order, and record late or incomplete sessions. Use the anonymous ID in the pilot template. Collect consent separately from study data.
- Run `python research/pilot_analysis.py research/pilot_template.csv --approved` on approved records. Report pairs, missing sessions, mean changes and group difference. A wide interval and small sample limit inference. The pilot is pending approval and participation.

## Teaching review

Use `research/teaching_review.csv` independently from learner outcomes. Review each listed scenario with the question, input, generated hint, observed mastery and next question. For every 0–2 field, use 0 for absent or incorrect, 1 for partially suitable and 2 for suitable. Mark leakage if the hint supplies an answer or distinctive key point to the follow-up. Explain the justification in notes. Preserve actual model outputs and keep human judgments separate from any automated checks.
