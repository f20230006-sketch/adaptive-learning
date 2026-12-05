"""Join candidate versions without replacing a frozen answer or an external draft's source text."""
from collections import Counter
from difflib import SequenceMatcher
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

import catalog
import scoring

DATA = Path(catalog.DATASET_DIR)
TEAM = DATA / "team_v1"


def read(path):
    with path.open(encoding="utf-8-sig") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    if len({row["answer_id"] for row in rows}) != len(rows):
        raise ValueError(f"Duplicate answer ID in {path.name}")
    return {r["answer_id"]: r for r in rows}


def datasets():
    return read(DATA / "answers.jsonl"), read(TEAM / "answers.jsonl"), read(TEAM / "length-probe-v1.jsonl")


def candidates():
    frozen, _, probes = datasets()
    if frozen.keys() & probes.keys() or any(r["split"] != "test_probe" for r in probes.values()):
        raise ValueError("The length-probe condition must be disjoint")
    return {**frozen, **probes}


def text_hash(row):
    return sha256(row["learner_answer"].encode()).hexdigest()


def audit():
    frozen, team, probes = datasets()
    if set(team) - set(frozen) != set(probes) or any(team[i] != r for i, r in probes.items()):
        raise ValueError("Length probe mismatch")
    questions, misconceptions, splits = catalog.load_catalog()
    expanded = json.loads((Path(catalog.DATA_DIR) / "questions-expanded-v1.json").read_text(encoding="utf8"))["questions"]
    if len({q["id"] for q in expanded}) != len(expanded) or any(q not in expanded for q in questions.values()):
        raise ValueError("Catalogue lost original definitions or introduced duplicate IDs")
    pair_changes = {}
    for i in sorted(frozen.keys() & team.keys()):
        changes = sorted(k for k in frozen[i].keys() | team[i].keys() if frozen[i].get(k) != team[i].get(k))
        if changes:
            pair_changes[i] = {"fields": changes, "split": frozen[i]["split"],
                "frozen_text_sha256": text_hash(frozen[i]), "team_text_sha256": text_hash(team[i]),
                "recorded_source": [frozen[i]["source"], team[i]["source"]]}
    drafts = read(DATA / "prelabel_cache.jsonl")
    valid, invalid, comparable = {}, {}, {}
    for i, record in drafts.items():
        row, label = team[i], record.get("label")
        question = questions[row["question_id"]]
        allowed = {m["id"] for m in catalog.allowed_misconceptions(question, misconceptions)}
        if (not label or len(label["concept_coverage"]) != len(question["expected_concepts"])
                or set(label["concept_coverage"]) - set(catalog.COVERAGE_STATUSES)
                or set(label["misconceptions"]) - allowed or type(label["states_wrong_fact"]) is not bool
                or label["correctness"] != scoring.correctness_from(label["concept_coverage"], bool(label["misconceptions"]),
                    label["states_wrong_fact"]) or not label["evidence"].strip()):
            invalid[i] = "rubric shape, scoring, or evidence failure"
            continue
        valid[i] = label
        if i not in frozen or pair_changes.get(i, {}).get("fields", []) == []:
            comparable[i] = label
    extra = [q for q in expanded if q["id"] not in questions]
    near = [{"new": q["id"], "frozen": old["id"], "ratio": round(value,3)}
            for q in extra for old in questions.values()
            if (value := SequenceMatcher(None, q["question"].casefold(), old["question"].casefold()).ratio()) >= .68]
    return {
        "frozen_sha256": sha256((DATA / "answers.jsonl").read_bytes()).hexdigest(),
        "team_snapshot_sha256": sha256((TEAM / "answers.jsonl").read_bytes()).hexdigest(),
        "length_probe_sha256": sha256((TEAM / "length-probe-v1.jsonl").read_bytes()).hexdigest(),
        "version": "unified-candidates-v1", "frozen": "rubrics-v1", "app_catalogue": "expanded-v1",
        "counts": {"original": len(frozen), "team_snapshot": len(team), "unified_candidates": len(candidates()),
                   "splits": dict(Counter(r["split"] for r in candidates().values())),
                   "local_recorded_human_edits": sum(r["source"] == "human_edited" for r in frozen.values()),
                   "team_recorded_human_edits": sum(r["source"] == "human_edited" for r in team.values()),
                   "approved_gold": sum(bool(r.get("gold")) for r in candidates().values()),
                   "unchanged_shared_rows": len(frozen.keys() & team.keys())-len(pair_changes),
                   "changed_shared_rows": len(pair_changes),
                   "missing_from_team": sorted(frozen.keys()-team.keys())},
        "row_differences": pair_changes,
        "catalogue": {"frozen_questions": len(questions), "expanded_questions": len(expanded),
                      "new_numerical": sum(q["type"] == "numerical" for q in extra),
                      "additions_by_skill": dict(Counter(q["skill"] for q in extra)),
                      "close_wording": near, "controlled_misconceptions": len(misconceptions)},
        "probe": {"count": len(probes), "categories": dict(Counter(r["category"] for r in probes.values())),
                  "mean_word_count": {c: mean(len(r["learner_answer"].split()) for r in probes.values() if r["category"] == c)
                                      for c in sorted({r["category"] for r in probes.values()})}},
        "provider_drafts": {"record_count": len(drafts), "rubric_valid": len(valid), "failures": invalid,
             "models": dict(Counter(r["model"] for r in drafts.values())), "provenance": "Groq Qwen draft, team snapshot",
             "raw_completion_available": False, "training_eligible": 0,
             "same_input_comparables": len(comparable),
             "score_distribution": dict(Counter(l["correctness"] for l in valid.values())),
             "concept_status_distribution": dict(Counter(s for l in valid.values() for s in l["concept_coverage"])),
             "misconception_frequency": dict(Counter(m for l in valid.values() for m in l["misconceptions"])),
             "missing_misconception_on_draft_category": sum(team[i]["category"] == "misconception" and not l["misconceptions"] for i,l in valid.items()),
             "factual_error_flags": sum(l["states_wrong_fact"] for l in valid.values()),
             "adversarial_scores": dict(Counter(l["correctness"] for i,l in valid.items() if team[i]["category"]=="adversarial")),
             "train_without_misconception": sum(team[i]["split"]=="train" and not l["misconceptions"] for i,l in valid.items())},
    }


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    a.output.write_text(json.dumps(audit(),ensure_ascii=False,indent=2)+"\n",encoding="utf8")
