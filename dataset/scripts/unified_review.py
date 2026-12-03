"""Unified reviewer packets and a provenance-preserving legacy CSV intake."""
import argparse
from collections import Counter
import csv
import hashlib
from itertools import combinations
import json
from pathlib import Path

import catalog
from export_labelling_sheet import DEFAULT_SEED, build_rows
from import_labels import parse_correctness, parse_misconceptions, rubric_score
from prelabel import stratified_sample
from review_agreement import summarize
from unified_dataset import DATA, datasets, candidates, read, text_hash

REVIEWERS = ("krish", "karishma", "yuvaraj")


def encode_packet(template, destination, identity, header, rows):
    blob = json.dumps({"id": identity, "header": header, "rows": rows}, ensure_ascii=False).replace("<", "\\u003c")
    destination.write_text(template.replace("{{PACKET}}", blob), encoding="utf8")


def prepare(output, paired_file):
    pool = {i:r for i,r in candidates().items() if r["split"] != "train"}
    frozen, team, _ = datasets()
    questions, labels, _ = catalog.load_catalog()
    paired = json.loads(paired_file.read_text(encoding="utf8"))
    if len(paired) != 17 or set(paired) - set(pool):
        raise ValueError("Expected the prior 17-case paired assignment")
    header, rows = build_rows(DEFAULT_SEED, pool.values())
    header += ["evidence", "cap", "review_mode", "answer_version"]
    cells = {r[0]:r for r in rows}
    prior_blind = {r[0] for r in stratified_sample(rows, pool, .2, __import__("random").Random(20261202))}
    loads = Counter(person for pair in paired.values() for person in pair.values())
    plan = {i: {"primary": pair["primary"], "secondary": pair["secondary"], "blind_required": True}
            for i,pair in paired.items()}
    order = sorted(pool, key=lambda i: ({"dev":0,"test_seen":1,"test_unseen":2,"test_probe":3}[pool[i]["split"]], i))
    for i in order:
        if i in plan:
            continue
        secondary = "karishma" if i in prior_blind else None
        person = min((n for n in REVIEWERS if n != secondary), key=lambda n:(loads[n],n))
        plan[i] = {"primary": person, "secondary": secondary, "blind_required": pool[i]["split"] == "dev"}
        loads[person] += 1
        if secondary:
            loads[secondary] += 1
    drafts = read(DATA / "prelabel_cache.jsonl")
    folder = output / "reviewer-packets"
    folder.mkdir(parents=True, exist_ok=True)
    private = output / "coordinator"
    private.mkdir(exist_ok=True)
    (private/"assignments.json").write_text(json.dumps(plan,indent=2)+"\n",encoding="utf8")
    template = Path(__file__).with_name("reviewer_packet.html").read_text(encoding="utf8")
    assisted_template = template.replace('  node("h3", "Concept coverage", card);',
        '''  if (row.suggestion) {
    const details = node("details", "", card);
    node("summary", "Archived AI suggestion. This review is assisted.", details);
    node("pre", JSON.stringify(row.suggestion, null, 2), details);
  }
  node("h3", "Concept coverage", card);''')
    counts = {}
    for name in REVIEWERS:
        blind, assisted = [], []
        for i in order:
            pair = plan[i]
            if name not in (pair["primary"],pair["secondary"]):
                continue
            r = pool[i]
            q = questions[r["question_id"]]
            base = {"id":i,"question":q["question"],"answer":r["learner_answer"],"concepts":q["expected_concepts"],
                    "allowed":[{k:m[k] for k in ("id","name","description")}
                               for m in catalog.allowed_misconceptions(q,labels)]}
            # Hold paired and dev cases blind. Offer the assisted alternatives only for exact-version single reviews.
            has_same_input = text_hash(r) == text_hash(team[i])
            if not pair["blind_required"] and not pair["secondary"] and has_same_input and drafts[i].get("label"):
                assisted.append({**base,"suggestion":drafts[i]["label"],"csv":cells[i]+["","","assisted",text_hash(r)]})
            blind.append({**base,"csv":cells[i]+["","","blind",text_hash(r)]})
        encode_packet(template, folder/f"{name}-blind.html", f"unified-blind-{name}", header, blind)
        encode_packet(assisted_template, private/f"{name}-assisted-alternative.html",
                      f"unified-assisted-{name}", header, assisted)
        counts[name]={"blind_assignments":len(blind),"optional_assisted_subset":len(assisted)}
    return counts


def intake(source, reviewer, mode, output):
    canonical, team, _ = datasets()
    canonical = candidates()
    questions, labels, _ = catalog.load_catalog()
    rows = []
    seen = set()
    with source.open(encoding="utf-8-sig",newline="") as stream:
        for row in csv.DictReader(stream):
            i = row["answer_id"]
            if i in seen or i not in canonical:
                raise ValueError(f"Unknown or duplicate answer ID {i}")
            seen.add(i)
            if row.get("review_mode") and row["review_mode"] != mode:
                raise ValueError(f"Review mode mismatch on {i}")
            if "llm_correctness" in row and row.get("llm_correctness") and mode != "assisted":
                raise ValueError("A prefilled legacy sheet cannot be imported as blind")
            # CSV protects cells beginning with formula prefixes. Compare only after undoing that quoting
            # for the canonical answer check.
            text = row.get("learner_answer","")
            if len(text)>1 and text[0]=="'" and text[1] in "=+@-":
                text=text[1:]
            versions = [r for r in (canonical[i],team[i]) if r["learner_answer"]==text]
            if not versions:
                raise ValueError(f"Unrecognized answer text for {i}")
            r=versions[0]
            q=questions[r["question_id"]]
            coverage=[row[f"concept_{j}_status"].strip() for j in range(1,len(q["expected_concepts"])+1)]
            if not any(coverage) and not row.get("correctness"):
                continue
            errors=[]
            score=parse_correctness(row.get("correctness"),i,errors)
            selected=parse_misconceptions(row.get("misconceptions"),
                {m["id"] for m in catalog.allowed_misconceptions(q,labels)},i,errors)
            cap=row.get("cap") or ("core misconception" if selected else "none")
            # Legacy sheets did not expose the factual cap. Preserve the claim for adjudication.
            if not row.get("cap") and score==.75 and coverage and set(coverage)<=set(catalog.COVERAGE_STATUSES) and rubric_score(coverage,"none")==1:
                cap="other incorrect claim"
            if errors or set(coverage)-set(catalog.COVERAGE_STATUSES) or cap not in (
                    "none","core misconception","other incorrect claim") or score!=rubric_score(coverage,cap):
                raise ValueError(f"Invalid rubric judgment on {i}")
            rows.append({"answer_id":i,"reviewer":reviewer,"mode":mode,"concept_coverage":coverage,"correctness":score,
                         "misconceptions":selected,"cap":cap,"evidence":row.get("evidence") or None,"notes":row.get("notes",""),
                         "answer_sha256":text_hash(r),"matches_frozen_or_probe":text_hash(r)==text_hash(canonical[i]),
                         "original_csv_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),"approved_reference":False})
    with output.open("x",encoding="utf8",newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row,ensure_ascii=False)+"\n")
    return len(rows)


def agreement(plan_file, returns):
    plan = json.loads(plan_file.read_text(encoding="utf8"))
    canonical = candidates()
    decisions = {}
    excluded = Counter()
    for path in returns:
        with path.open(encoding="utf8") as stream:
            for line in stream:
                review = json.loads(line)
                identity = review["answer_id"]
                pair = plan.get(identity, {})
                reviewer = review["reviewer"]
                if (review["mode"] != "blind" or not review.get("evidence")
                        or reviewer not in (pair.get("primary"), pair.get("secondary"))
                        or review["answer_sha256"] != text_hash(canonical[identity])):
                    excluded["ineligible"] += 1
                    continue
                key = identity, reviewer
                if key in decisions:
                    raise ValueError(f"Duplicate eligible blind decision for {identity}, {reviewer}")
                decisions[key] = {**review, "annotator": reviewer}
    results = []
    for first, second in combinations(REVIEWERS, 2):
        rows = []
        for identity, pair in plan.items():
            if {pair["primary"], pair["secondary"]} != {first, second}:
                continue
            labels = [decisions[key] for name in (first, second) if (key := (identity, name)) in decisions]
            rows.append({"answer_id":identity, "question_id":canonical[identity]["question_id"],
                         "labels":labels, "gold":None})
        results.append(summarize(rows, first, second))
    return {"paired_assignments":sum(item["rows"] for item in results),
            "paired_returns":sum(item["paired_rows"] for item in results),
            "exclusions":dict(excluded), "per_pair":results}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    tasks=parser.add_subparsers(dest="task",required=True)
    gen=tasks.add_parser("prepare")
    gen.add_argument("output",type=Path)
    gen.add_argument("paired",type=Path)
    imp=tasks.add_parser("intake")
    imp.add_argument("input",type=Path)
    imp.add_argument("output",type=Path)
    imp.add_argument("--reviewer",choices=REVIEWERS,required=True)
    imp.add_argument("--mode",choices=["blind","assisted"],required=True)
    agree=tasks.add_parser("agreement")
    agree.add_argument("plan",type=Path)
    agree.add_argument("returns",type=Path,nargs="*")
    a=parser.parse_args()
    if a.task=="prepare":
        result=prepare(a.output,a.paired)
        print(json.dumps(result))
        (a.output/"review-counts.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    elif a.task=="intake":
        print(intake(a.input,a.reviewer,a.mode,a.output),"private judgments preserved")
    else:
        print(json.dumps(agreement(a.plan, a.returns), indent=2))
