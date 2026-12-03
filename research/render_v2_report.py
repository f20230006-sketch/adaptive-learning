"""Render the paper Markdown from the locally verified experiment summary."""
import argparse
import json
from pathlib import Path

LABELS = {"original": "Original adaptive", "fixed": "Unrestricted fixed", "random": "Unrestricted random",
          "strict_fixed": "Strict fixed", "strict_random": "Strict random", "hybrid": "Hybrid",
          "diagnostic_fixed": "Diagnostic fixed", "diagnostic_random": "Diagnostic random"}
ORDER = ("original", "strict_fixed", "strict_random", "fixed", "random", "hybrid", "diagnostic_fixed",
         "diagnostic_random")
GRADE_NAMES = {
    "Qwen/Qwen3-1.7B/original": "Qwen base, original",
    "Qwen/Qwen3-1.7B/grounded": "Qwen base, concept prompt",
    "Qwen/Qwen3-1.7B/grounded-schema": "Qwen base, schema enforced",
    "adaptivegen-v2-r8/original": "Initial LoRA r8",
    "adaptivegen-v2-counted/original": "Corrected LoRA r8",
    "lexical-rubric/lexical": "Lexical baseline",
}


def table(lines, headings):
    return "\n".join(["| " + " | ".join(headings) + " |",
                     "| " + " | ".join("---" for _ in headings) + " |",
                     *("| " + " | ".join(line) + " |" for line in lines)])


def render(template, summary, model_paths, demo, restart, hosted):
    rows = []
    for mode in ORDER:
        r = summary["selection"]["primary"][mode]
        rows.append([LABELS[mode], f'{r["precision"]:.3f}', f'{r["recall"]:.3f}',
                     f'{r["f1"]:.3f}', f'{r["mae"]:.3f}', f'{r["asked"]:.2f}', f'{r["covered"]:.2f}'])
    selection_table = table(rows, ["Policy", "Prec.", "Recall", "F1", "MAE", "Items", "Skills"])
    grades = summary["grading"]
    grade_rows = []
    for k, v in grades.items():
        none = k.endswith("/lexical")
        grade_rows.append([GRADE_NAMES.get(k, k), "—" if none else str(v.get("bare_json_first", 0)),
                           "—" if none else str(v.get("schema_first", 0)), str(v.get("accepted", 0)),
                           f'{v["mae_with_failure_penalty"]:.3f}', f'{v["pass_f1"]:.3f}', f'{v["label_f1"]:.3f}'])
    grading_table = table(grade_rows, ["Grader", "JSON", "Shape", "Accepted", "MAE", "Pass F1", "Label F1"])
    training = []
    for source in model_paths:
        r = json.loads(source.read_text(encoding="utf8"))
        corrected = "counted" in source.parent.name
        training.append([f'{r["lora_rank"]}' + (" corrected" if corrected else ""),
                         f'{r["options"]["learning_rate"]:.5f}',
                         f'{r["trainable_parameters"]:,}', f'{r["development"]["eval_loss"]:.4f}',
                         f'{r["peak_allocated_mib"]:.0f}', f'{r["duration_seconds"]:.0f}'])
    train_table = table(training, ["Rank", "LR", "Parameters", "Dev loss", "Peak MiB", "Seconds"])
    baseline = grades["Qwen/Qwen3-1.7B/original"]
    adapter = grades["adaptivegen-v2-r8/original"]
    constraint = grades.get("Qwen/Qwen3-1.7B/grounded-schema")
    grading_text = (
        f'The original base accepted {baseline.get("accepted", 0)}/12 after retry. The selected adapter '
        f'accepted {adapter.get("accepted", 0)}/12, with first-response JSON on '
        f'{adapter.get("bare_json_first", 0)}/12 and all-case MAE {adapter["mae_with_failure_penalty"]:.3f}. '
        "Format agreement is distinct from rubric accuracy. The raw file preserves incorrect scores and omitted labels."
    )
    if constraint:
        grading_text += (
            f' The schema-enforced candidate produced bare JSON on {constraint.get("bare_json_first", 0)}/12 '
            f'and accepted {constraint.get("accepted", 0)}/12 after quote and shape validation. '
            f'It matched {constraint.get("concept_matches", 0)} of {constraint.get("concepts", 0)} '
            "authored concept judgments when all abstentions count as unmatched. Production keeps the original prompt."
        )
    recovery = grades.get("adaptivegen-v2-counted/original")
    recovery_model = next((p for p in model_paths if "counted" in p.parent.name), None)
    if recovery_model and recovery:
        meta = json.loads(recovery_model.read_text(encoding="utf8"))
        recovery_text = (
            f'The corrected teacher removed the fixed example and enforced the actual concept count. '
            f'The recovery run used {meta["rows"]["train"]} train and {meta["rows"]["dev"]} development targets. '
            f'After independent reload it accepted {recovery.get("accepted",0)}/12 probes at '
            f'all-case MAE {recovery["mae_with_failure_penalty"]:.3f}. These targets remain synthetic.'
        )
    else:
        recovery_text = "A separate exact-count teacher run is retained as an audit of the prompt-copying failure."
    if demo.get("second_questions_differ") and restart.get("restart_verified_accounts"):
        demo_text = (f"The real local Qwen rehearsal completed in {demo['elapsed_seconds']:.2f} seconds. "
                     f"Both scripted trajectories advanced and diverged. {restart['restart_verified_accounts']} "
                     "accounts recovered their saved state and attempt counts after a local backend restart. "
                     "The browser evidence demonstrates registration, feedback, history and resume.")
    else:
        demo_text = "The packaged rehearsal trace records which real-model steps completed. Unsupported steps remain open."
    replacements = {"SELECTION_TABLE": selection_table, "GRADING_TABLE": grading_table,
                    "GRADING_FINDINGS": grading_text, "TRAIN_TABLE": train_table,
                    "DEMO_FINDINGS": demo_text, "DEPLOYMENT_FINDINGS": hosted, "RECOVERY_FINDINGS": recovery_text}
    for key, value in replacements.items():
        template = template.replace("{{" + key + "}}", value)
    return template


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path)
    parser.add_argument("summary", type=Path)
    parser.add_argument("rank8", type=Path)
    parser.add_argument("rank16", type=Path)
    parser.add_argument("demo", type=Path)
    parser.add_argument("restart", type=Path)
    parser.add_argument("deployment", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--recovery", type=Path)
    a = parser.parse_args()
    load = lambda p: json.loads(p.read_text(encoding="utf-8"))
    model_paths = [a.rank8, a.rank16] + ([a.recovery] if a.recovery else [])
    text = render(a.template.read_text(encoding="utf-8"), load(a.summary), model_paths,
                  load(a.demo), load(a.restart), a.deployment.read_text(encoding="utf-8").strip())
    a.output.write_text(text, encoding="utf-8")
