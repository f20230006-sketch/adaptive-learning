# AdaptiveGen provisional Qwen3 grader adapter

**Purpose.** Engineering smoke artifact for rubric-conditioned short-answer grading in Machine Learning fundamentals. The run verifies data formatting, training, checkpointing and independent inference.

**Base.** Qwen/Qwen3-1.7B, revision 70d244cc86ccca08cf5af4e1e306ecf908b1ad5e. Use the upstream model card and license. The full base weights are retrieved separately. [Model card](https://huggingface.co/Qwen/Qwen3-1.7B).

**Training.** Completion-only bfloat16 LoRA, rank 8, alpha 16, query and value projections, effective batch 2, 0.0002 learning rate, seed 20261125. The optimizer ran four updates, with 1,605,632 trainable parameters. It used eight assistant-authored training cases and two development cases, separate from the candidate answer corpus. Trainer and GPU information are preserved in run.json.

**Inference.** An independent process loaded the adapter. Two provisional development requests produced one bare JSON object and one fenced response. The base produced two bare JSON objects. In the test-set-reuse case, both model response texts identified the intended misconception but scored it 0.50 against a provisional score of 0.00. The fenced adapter response failed strict standalone JSON parsing. The dataset is too small and provisional to support a model quality comparison.

**Intended use.** Reproduce training and inspect format and inference. The demo uses the prompted base. Promotion and any academic grading require an approved held-out comparison and human review. The separately prompted teaching component received no fine-tuning.
