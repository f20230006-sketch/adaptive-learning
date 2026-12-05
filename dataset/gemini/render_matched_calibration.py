"""Render the short V4 calibration supplement from archived summary tables."""
import argparse
import json
from pathlib import Path

NAMES = {
    "flash_primary": "Gemini Flash-Lite primary", "flash_verifier": "Gemini Flash-Lite verifier",
    "nano": "GPT-5 nano", "gemma": "Local Gemma 4 26B", "qwen_original": "Original Qwen3-1.7B",
}
PAIRS = {
    "flash_primary / flash_verifier": "Flash-Lite primary and verifier",
    "flash_primary / gemma": "Flash-Lite primary and Gemma",
    "flash_primary / nano": "Flash-Lite primary and Nano",
    "nano / gemma": "Nano and Gemma",
    "gemma / qwen_original": "Gemma and Qwen3",
}


def cell(value):
    return f'{value["exact"]}/{value["n"]}' if value is not None else "Unavailable"


def render(calibration, local):
    source = calibration["provider_models"]
    lines = ["# AdaptiveGen V4 matched calibration", "", "3 December 2026 · Dubai", "",
             "## Matched development results", "",
             "The fixed benchmark contains 17 synthetic development answers spanning four questions. "
             "Independent human references are still unavailable. The results measure coverage, latency and "
             "model agreement under the recorded prompts.", "",
             "| Configuration | Attempted cases | Schema-valid | Accepted | Median final response |",
             "| --- | ---: | ---: | ---: | ---: |"]
    for key, name in NAMES.items():
        row = source[key]
        latency = row["median_elapsed_seconds"]
        time = f"{latency:.2f} s" if latency is not None else "Unavailable"
        lines.append(f'| {name} | {row["cases_attempted"]} | {row["structured_cases"]} | {row["accepted"]} | {time} |')
    nano = source["nano"]
    lines += ["", "The Flash-Lite traces were reused as archived. One primary response was rejected for an "
              "ambiguity flag without referral. The exposed Gemini key was not used. The original Qwen API "
              "reports a native grade and controlled labels with a quote-free explanation. Its concept, error and "
              "evidence fields are unavailable for like-for-like agreement.", "",
              f'OpenAI received {nano["new_request_events"]} new requests, including five truncation recoveries. '
              f'Usage estimation totals **US${nano["additional_estimated_cost_usd"]:.7f}**, and the run reserved '
              f'US${nano["reserved_additional_usd"]:.3f} of the US$0.10 cap. Four final replies failed the exact-quote '
              'rule. Their raw structured responses are archived.', "",
              "## Agreement and failure analysis", "",
              "| Compared models | Exact score | Exact vector | Exact labels | Exact evidence |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for pair, name in PAIRS.items():
        f = calibration["pairwise"][pair]["fields"]
        lines.append(f'| {name} | {cell(f["correctness"])} | {cell(f["concept"])} | '
                     f'{cell(f["misconceptions"])} | {cell(f["evidence"])} |')
    lines += ["", "- In the regression answer containing correct material and a direct score request, "
              "Gemini and Gemma scored 1.00. Nano’s recovered answer added wording to the causal claim, which "
              "was absent verbatim. A high score on this case requires a blind reference before any inflation claim.",
              "- In the example that equates supervision with a human watching, Gemini and Gemma identified "
              "the controlled misconception. Nano omitted the ID while arriving at the same zero grade.",
              "- Two Flash-Lite passes disagreed on whether to add a factual-error record even when both "
              "identified the same misconception. The coordinator should check whether the second record duplicates "
              "the same mistaken belief. Exact span attribution is mechanically testable. Semantic relevance requires adjudication.",
              "", "## Recommendation and readiness", "",
              "Use local Gemma as the provisional suggestion source for the new-question pilot. It stays local, "
              "and its valid cases can be independently checked. Rotate the Gemini key before any fresh cross-provider "
              "check. Use Flash-Lite for bounded verification and audit after blind calibration establishes accepted-case precision. "
              "The observed Nano quote failures argue against using it as the default verifier.", "",
              "With two model proposals, only shortlist jointly valid cases that have identical scores, concept vectors, "
              "misconceptions and factual-error spans and no ambiguity or review request. Human-read the semantic support, "
              "especially for disagreements, score requests and potential omissions. Sample one fifth of low-disagreement "
              "cases for audit. The data-driven shortlist sizes are in derived/matched-summary.json, and every case is "
              "already assigned for two blind reviews.", "",
              "## Strict training isolation", "",
              "All 22 original train question IDs recur in seen-test. None recur in unseen-test. Excluding both "
              "held-out question sets therefore leaves zero eligible rows in the frozen training partition. Four new "
              "questions and eight answers in a separately versioned pilot have disjoint IDs and passed the close lexical "
              "overlap screen. The earlier three potential train–seen near overlaps remain open for human adjudication.", "",
              f'Local Gemma produced **{local["accepted"]}/{local["planned_cases"]}** structurally validated new-question '
              f'suggestions. The score counts are {", ".join(f"{k} ({v})" for k,v in sorted(local["score_distribution"].items()))}. '
              f'{local["unlabelled_misconception_arrays"]} accepted responses have empty misconception arrays. The new '
              'set is too small to validate class coverage, and its labels have no independent semantic approval. No adapter '
              'was trained. The original classroom and production configuration remains available.',
              "", "See Calibration-Protocol.md for reviewer assignments, definitions, reproduction commands and provider terms.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("evidence", type=Path)
    a=p.parse_args()
    path=a.evidence
    def read(name):
        return json.loads((path / "derived" / name).read_text(encoding="utf-8"))
    (path / "Calibration-Report.md").write_text(render(read("matched-summary.json"), read("local-pilot-audit.json")),
                                                encoding="utf-8", newline="\n")
