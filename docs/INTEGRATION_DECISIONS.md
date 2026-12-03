# Integration decisions

- Keep the original 33 questions and 441 answer records byte-for-byte. Use `expanded-v1` for the classroom and new development experiments. Keep the `test_probe` length cohort out of training and historical tests.
- Store the exact team corpus and split snapshots, plus a separate 20-row probe file. Use answer SHA-256 when joining drafts and human judgments. A shared ID alone does not establish compatibility.
- Keep the original grader, running mean and legacy tutoring defaults. Set the classroom launcher explicitly to local Qwen, hybrid selection and typed interventions. Experimental confidence and its threshold are opt-in.
- Preserve diagnostic probing and the 0.60 instructional prerequisite threshold. New development simulations use their own filenames and seeds.
- Keep the five V4 matched grader traces and the 461 team machine drafts as suggestions or research evidence. The approval threshold for training and scientific claims requires a blinded adjudicated reference and an eligible question split.
- Treat dynamically generated questions and a learner gain study as instructor-review work. The package includes a pilot protocol and explicit teaching limitations.
- Keep the incoming Colab notebook as a historical workflow reference. The supported unified trainer export requires explicit pre-approved references. The checkpoint and training artifacts describe the original experimental runs.
- Keep historical archives and recorded V3 demo available. Leave shared branch updates and deployment pending explicit authorization.


## Evaluation boundaries

The hybrid uses unobserved skills as a coverage and uncertainty proxy, excludes answered IDs within each round, checks mastery weakness, and enforces prerequisites for instruction. It does not assign independent learning-importance or information-gain weights. Introducing weights or additional repetition penalties would require a defined development objective and evidence. Confidence can withhold a measurement in the experimental policy. It does not independently override selection permissions.

Review model terms before new use of service outputs. The Groq agreement references separate model terms and restricts competing uses of its cloud services. OpenAI applies competitive-model restrictions and defined exceptions. The Gemini API terms and the model-specific license must also be checked. The unified release retains provider drafts for annotation audit. It uses independent approved references for any future training export. [Groq Services Agreement](https://console.groq.com/docs/legal/services-agreement) [OpenAI Services Agreement](https://openai.com/policies/services-agreement/) [Gemini API terms](https://ai.google.dev/gemini-api/terms)
