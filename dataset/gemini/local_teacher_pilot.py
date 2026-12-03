"""Probe the cached Apache-2.0 Gemma teacher on screened development cases."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from annotation import CORPUS_HASH, HERE, PROMPTS, SCHEMA, calibration, catalog, corpus, digest, payload, strict_json, validated
from annotate_gemini import append_event, read_events, read_json, run_lock, write_json

MODEL = "gemma4:26b"
ORIGIN = "http://127.0.0.1:11445"


def api(route, body=None, timeout=15):
    data = json.dumps(body).encode() if body is not None else None
    request = Request(ORIGIN + route, data=data, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=timeout) as result:
        return json.load(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int, choices=range(1, 7), default=6)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--matched", action="store_true")
    parser.add_argument("--reuse", type=Path, help="Prior same-configuration run")
    args = parser.parse_args()
    rows = corpus()
    selected = {}
    for aid in calibration(rows):
        selected.setdefault(rows[aid]["category"], aid)
    ids = calibration(rows) if args.matched else list(selected.values())
    models = {item["name"]: item for item in api("/api/tags")["models"]}
    if MODEL not in models:
        parser.error("The loopback service must already have the named local weights")
    model = models[MODEL]
    manifest = {"dataset_sha256": CORPUS_HASH, "split": "dev", "answer_ids": ids,
                "model_by_role": {"first": MODEL}, "local_model_digest": model["digest"],
                "generation_config": {"num_ctx": 3072, "num_predict": 1200, "temperature": 0, "think": False},
                "license": "Apache-2.0", "purpose": "development-only local teacher feasibility",
                "prompt_versions": {"first": "annotator-v1"},
                "prompt_sha256": sha256(PROMPTS["first"].encode()).hexdigest(),
                "schema_sha256": digest(HERE / "annotation-schema.json")}
    questions, labels, _ = catalog.load_catalog()
    with run_lock(args.output):
        card, log = args.output / "run.json", args.output / "events.jsonl"
        if card.exists() and read_json(card) != manifest:
            raise ValueError("Local run inputs changed")
        if not card.exists():
            write_json(card, manifest)
        completed = {e["answer_id"] for e in read_events(log) if e["event"] in {"validated", "rejected"}}
        if args.reuse:
            prior = read_json(args.reuse / "run.json")
            for field in ("dataset_sha256", "split", "model_by_role", "local_model_digest",
                          "generation_config", "prompt_versions", "prompt_sha256", "schema_sha256"):
                if prior[field] != manifest[field]:
                    raise ValueError("Prior Gemma run has a different configuration")
            for entry in read_events(args.reuse / "events.jsonl"):
                aid = entry["answer_id"]
                if aid in ids and aid not in completed and entry["event"] == "validated":
                    append_event(log, {**entry, "reused": True})
                    completed.add(aid)
        for aid in (ids if args.matched else ids[:args.limit]):
            if aid in completed:
                continue
            item = payload(rows[aid], questions, labels)
            base = {"answer_id": aid, "role": "first", "model": MODEL}
            append_event(log, {**base, "event": "request"})
            start = time.perf_counter()
            try:
                response = api("/api/chat", {
                    "model": MODEL, "stream": False, "think": False, "format": SCHEMA,
                    "keep_alive": "2m", "options": {"temperature": 0, "num_ctx": 3072, "num_predict": 1200},
                    "messages": [{"role": "system", "content": PROMPTS["first"]},
                                 {"role": "user", "content": json.dumps(item, ensure_ascii=False)}],
                }, timeout=args.timeout)
            except (URLError, TimeoutError) as error:
                append_event(log, {**base, "event": "api_error", "status": getattr(error, "code", None),
                                   "error_type": type(error).__name__})
                continue
            raw = response.get("message", {}).get("content", "")
            record = {**base, "provider_response": response, "response_text": raw,
                      "elapsed_seconds": round(time.perf_counter() - start, 3)}
            try:
                grade = validated(strict_json(raw), item)
            except ValueError as error:
                append_event(log, {**record, "event": "rejected", "reason": str(error)})
            else:
                append_event(log, {**record, "event": "validated", "annotation": grade})


if __name__ == "__main__":
    main()
