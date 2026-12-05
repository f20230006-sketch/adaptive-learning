# AdaptiveGen candidate answer dataset

Candidate dataset-v1 under frozen rubrics-v1. This corpus contains 441 authored or generated answers to 33 short-answer questions across 15 Machine Learning skills and a controlled vocabulary of 38 misconception labels. The metadata identifies 351 generated answers and 90 human-edited answers. The rows are not learner pilot records. Primary and secondary reviews, agreement and adjudicated gold are pending.

The training and seen-test pools share 22 questions and use different answer IDs. Development has four exclusive questions, and the unseen test has seven different questions. Counts are 265 train, 48 dev, 44 seen test and 84 unseen test. The supplemental normalized overlap check found three same-question train/seen-test pairs above the flag threshold. Use the packaged audit file for the exact IDs and values. Review these cases before the final split freeze.

Use the corpus with the frozen question, skill and misconception files. Generation categories and target misconception metadata are design intent. The blind review workflow exposes only permitted rubric material. Keep participant data and credentials in separately authorized storage.
