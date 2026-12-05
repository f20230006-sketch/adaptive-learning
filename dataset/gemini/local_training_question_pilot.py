"""Generate a separately sourced training-partition pilot with local Gemma only."""
import argparse
from difflib import SequenceMatcher
from hashlib import sha256
import json
from pathlib import Path
import time

from annotation import CORPUS_HASH, HERE, PROMPTS, SCHEMA, catalog, corpus, digest, strict_json, validated
from annotate_gemini import append_event, read_events, read_json, run_lock, write_json
from local_teacher_pilot import MODEL, api


def pilot_cases(corpus_path):
    frozen, misconceptions, _ = catalog.load_catalog()
    rows = corpus()
    pilot = read_json(corpus_path)
    used = set()
    for q in pilot["questions"]:
        qid = q["question_id"]
        if qid in frozen or qid in used or not qid.startswith("q_v4_"):
            raise ValueError("Pilot question namespace intersects the frozen bank")
        used.add(qid)
        if any(SequenceMatcher(None, q["question"].casefold(), old["question"].casefold()).ratio() >= .75
               for old in frozen.values()):
            raise ValueError("High lexical similarity to a frozen question")
        allowed = [{"id": x["id"], "description": x["description"]}
                   for x in catalog.allowed_misconceptions({"id": qid, "skill": q["skill"]}, misconceptions)]
        for a in q["answers"]:
            aid = a["answer_id"]
            if aid in rows or aid in used or not aid.startswith("v4_train_"):
                raise ValueError("Pilot answer namespace intersects the frozen bank")
            used.add(aid)
            yield {"answer_id": aid, "question_id": qid, "question": q["question"],
                   "candidate_answer": a["answer"], "allowed_misconceptions": allowed,
                   "concepts": [{"id": f"c{i}", "text": c} for i, c in enumerate(q["concepts"], 1)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = HERE / "new_question_pilot.json"
    cases = list(pilot_cases(source))
    models = {item["name"]: item for item in api("/api/tags")["models"]}
    model = models[MODEL]
    meta = {"pilot_sha256": digest(source), "frozen_corpus_sha256": CORPUS_HASH, "model": MODEL,
            "model_digest": model["digest"], "prompt_sha256": sha256(PROMPTS["first"].encode()).hexdigest(),
            "schema_sha256": digest(HERE / "annotation-schema.json"), "scope": "unapproved local silver",
            "answer_ids": [x["answer_id"] for x in cases], "training_eligible": False}
    with run_lock(args.output):
        card, log = args.output / "run.json", args.output / "events.jsonl"
        if card.exists() and read_json(card) != meta:
            raise ValueError("Pilot configuration changed")
        if not card.exists():
            write_json(card, meta)
        completed = {e["answer_id"] for e in read_events(log) if e["event"] in {"validated", "rejected"}}
        for item in cases:
            aid = item["answer_id"]
            if aid in completed:
                continue
            append_event(log, {"event": "request", "answer_id": aid})
            start = time.perf_counter()
            response = api("/api/chat", {"model": MODEL, "stream": False, "think": False,
                "format": SCHEMA, "keep_alive": "2m",
                "options": {"temperature": 0, "num_ctx": 3072, "num_predict": 1200},
                "messages": [{"role": "system", "content": PROMPTS["first"]},
                             {"role": "user", "content": json.dumps(item, ensure_ascii=False)}]}, timeout=180)
            raw = response.get("message", {}).get("content", "")
            entry = {"answer_id": aid, "provider_response": response, "response_text": raw,
                     "elapsed_seconds": round(time.perf_counter() - start, 3), "training_eligible": False}
            try:
                grade = validated(strict_json(raw), item)
            except ValueError as error:
                append_event(log, {**entry, "event": "rejected", "reason": str(error)})
            else:
                append_event(log, {**entry, "event": "validated", "annotation": grade})


if __name__ == "__main__":
    main()
