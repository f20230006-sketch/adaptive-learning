"""Run two blind-to-each-other Gemini passes or inspect project model metadata."""
import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import time

from annotation import (
    CORPUS_HASH, FREE_MODELS, HERE, PROMPTS, SCHEMA, calibration, catalog, corpus,
    digest, eligible, payload, strict_json, validated,
)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def provider_message(error):
    message = str(getattr(error, "message", ""))
    key = os.environ.get("GEMINI_API_KEY")
    if key:
        message = message.replace(key, "[redacted]")
    return re.sub(r"(?:AQ\.[\w-]{24,}|AIza[\w-]{20,})", "[redacted]", message)[:500]


def sdk_client(timeout):
    from google import genai
    from google.genai import types

    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise ValueError("Set GEMINI_API_KEY in the environment")
    return genai.Client(api_key=key, vertexai=False, http_options=types.HttpOptions(
        timeout=int(timeout * 1000), retry_options=types.HttpRetryOptions(attempts=1)))


def models(client):
    return [{"name": m.name, "actions": m.supported_actions} for m in client.models.list()]


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_events(path):
    if not path.exists():
        return []
    # Each complete event ends with LF. A crash can leave only the final line partial.
    lines = path.read_bytes().splitlines(keepends=True)
    events = []
    for i, line in enumerate(lines):
        if i == len(lines) - 1 and not line.endswith(b"\n"):
            break
        events.append(json.loads(line))
    return events


@contextmanager
def run_lock(output):
    output.mkdir(parents=True, exist_ok=True)
    lock = output / ".writer.lock"
    with lock.open("x", encoding="utf-8") as stream:
        stream.write(str(os.getpid()))
    try:
        yield
    finally:
        lock.unlink()


def append_event(path, event):
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps({"utc": now(), **event}, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def check_plan(plan, rows, args):
    ids = plan["answer_ids"]
    split = plan["split"]
    if plan["dataset_sha256"] != CORPUS_HASH or split not in {"dev", "train"}:
        raise ValueError("Plan must target the frozen synthetic train/dev candidates")
    if not ids or len(set(ids)) != len(ids) or any(
            aid not in rows or rows[aid]["split"] != split or not eligible(rows[aid]) for aid in ids):
        raise ValueError("Unknown, duplicate, private or out-of-split case")
    if plan.get("external_approval") != "approved synthetic content" or not str(plan.get("approved_by", "")).strip():
        raise ValueError("Document a human outbound text check on the plan before making calls")
    if split == "dev" and ids != calibration(rows):
        raise ValueError("Use the fixed development calibration plan")
    if split == "train":
        approval = read_json(args.calibration_approval) if args.calibration_approval else {}
        if (approval.get("dataset_sha256") != CORPUS_HASH or not str(approval.get("approved_by", "")).strip()
                or set(approval.get("blind_reference_ids", [])) != set(calibration(rows))
                or approval.get("decision") != "approve annotation assistance"):
            raise ValueError("Training-partition work requires coordinator approval after blind calibration")
    return ids


def approved_models(names, first, second):
    visible = {m["name"].removeprefix("models/") for m in names
               if "generateContent" in (m["actions"] or []) and m["name"]}
    candidates = [name for name in FREE_MODELS if name in visible]
    first = first or (candidates[0] if candidates else None)
    second = second or next((name for name in candidates if name != first), first)
    if first not in candidates or second not in candidates:
        raise ValueError("Both requested models must be documented free-tier candidates exposed by this project")
    return {"first": first, "second": second}


def generate(client, item, role, model):
    from google.genai import types

    response = client.models.generate_content(model=model, contents=json.dumps(item, ensure_ascii=False),
        config=types.GenerateContentConfig(
            system_instruction=PROMPTS[role], response_mime_type="application/json", response_json_schema=SCHEMA,
            max_output_tokens=2400, thinking_config=types.ThinkingConfig(thinking_level="low")))
    # Preserve the structured provider response without SDK HTTP headers or the request object.
    return response.model_dump(mode="json", exclude={"sdk_http_response"}, exclude_none=True), response.text or ""


def process(args, client, items, model_by_role, event_path):
    events = read_events(event_path)
    if event_path.is_file():
        with event_path.open("rb+") as stream:
            data = stream.read()
            if data and not data.endswith(b"\n"):
                stream.truncate(data.rfind(b"\n") + 1)
    complete = {(e["answer_id"], e["role"]) for e in events if e["event"] in {"validated", "rejected"}}
    n = sum(e["event"] == "request" for e in events)
    attempts = Counter((e["answer_id"], e["role"]) for e in events
                       if e["event"] == "request")
    unavailable = Counter()
    # A quota stop remains explicit on restart.
    if events and events[-1].get("status") == 429 and not args.resume_after_rate_limit:
        return "rate_limited"
    for item in items:
        for role, model in model_by_role.items():
            key = (item["answer_id"], role)
            if key in complete:
                continue
            base = {"answer_id": key[0], "role": role, "model": model}
            while attempts[key] < args.retries + 1:
                if n >= args.max_requests:
                    return "request_budget"
                if n:
                    time.sleep(args.delay)
                n += 1
                attempts[key] += 1
                append_event(event_path, {**base, "event": "request", "number": n, "attempt": attempts[key]})
                start = time.perf_counter()
                try:
                    response, raw = generate(client, item, role, model)
                except Exception as error:
                    code = getattr(error, "code", None)
                    append_event(event_path, {**base, "event": "api_error", "status": code,
                                             "error_type": type(error).__name__,
                                             "provider_message": provider_message(error),
                                             "elapsed_seconds": round(time.perf_counter() - start, 3)})
                    if code == 429:
                        return "rate_limited"
                    if code in {400, 401, 403, 404}:
                        return "provider_configuration_error"
                    if code == 503:
                        unavailable[model] += 1
                        if unavailable[model] >= 3:
                            return "provider_overloaded"
                    if code not in {None, 408, 500, 502, 503, 504}:
                        return "provider_error"
                    if attempts[key] <= args.retries:
                        time.sleep(min(60, 2 ** attempts[key]))
                    continue
                received = {**base, "elapsed_seconds": round(time.perf_counter() - start, 3),
                            "provider_response": response, "response_text": raw}
                unavailable[model] = 0
                try:
                    annotation = validated(strict_json(raw), item)
                except ValueError as error:
                    detail = "malformed JSON" if isinstance(error, json.JSONDecodeError) else str(error)
                    append_event(event_path, {**received, "event": "rejected", "reason": detail})
                else:
                    append_event(event_path, {**received, "event": "validated", "annotation": annotation})
                break
    return "processed"


def reuse_reviewer(source, target, meta):
    former = read_json(source / "run.json")
    for field in ("dataset_sha256", "split", "answer_ids", "candidate_plan_sha256", "rubrics_version",
                  "schema_sha256", "catalog_sha256", "generation_config"):
        if former[field] != meta[field]:
            raise ValueError("Reviewer traces came from incompatible inputs")
    for field in ("model_by_role", "prompt_sha256", "prompt_versions"):
        if former[field]["second"] != meta[field]["second"]:
            raise ValueError("Reviewer model or prompt changed")
    source_events = source / "events.jsonl"
    existing = {(row["answer_id"], row["role"]) for row in read_events(target)
                if row["event"] in {"validated", "rejected"}}
    for row in read_events(source_events):
        key = row["answer_id"], row["role"]
        if key[1] == "second" and key not in existing and row["event"] in {"validated", "rejected"}:
            append_event(target, {**row, "reused": True, "source_events_sha256": digest(source_events)})
            existing.add(key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("output", type=Path)
    discovery = sub.add_parser("discover")
    discovery.add_argument("output", type=Path)
    run = sub.add_parser("run")
    run.add_argument("plan", type=Path)
    run.add_argument("output", type=Path)
    run.add_argument("--model")
    run.add_argument("--reviewer-model")
    run.add_argument("--reuse-reviewer", type=Path)
    run.add_argument("--confirm-free-project", action="store_true")
    run.add_argument("--calibration-approval", type=Path)
    run.add_argument("--max-requests", type=int, default=6)
    run.add_argument("--limit", type=int, default=3)
    run.add_argument("--delay", type=float, default=5)
    run.add_argument("--timeout", type=float, default=45)
    run.add_argument("--retries", type=int, default=2)
    run.add_argument("--resume-after-rate-limit", action="store_true")
    args = parser.parse_args()
    if args.command == "prepare":
        write_json(args.output, {"dataset_sha256": CORPUS_HASH, "split": "dev",
                                 "answer_ids": calibration(corpus()), "external_approval": "pending",
                                 "approved_by": ""})
        return
    if args.command == "discover":
        with sdk_client(20) as client:
            write_json(args.output, {"models": models(client), "generation_requests": 0})
        return
    if not args.confirm_free_project:
        parser.error("Verify the matching project shows Free in Google AI Studio before enabling generation")
    if args.limit < 1 or args.max_requests < 1 or args.delay < 1 or args.timeout < 1 or not 0 <= args.retries <= 5:
        parser.error("Invalid budget, throttle, timeout or retry settings")
    plan, rows = read_json(args.plan), corpus()
    ids = check_plan(plan, rows, args)
    questions, labels, splits = catalog.load_catalog()
    items = [payload(rows[aid], questions, labels) for aid in ids[:args.limit]]
    with run_lock(args.output), sdk_client(args.timeout) as client:
        model_by_role = approved_models(models(client), args.model, args.reviewer_model)
        metadata = {"dataset_sha256": CORPUS_HASH, "split": plan["split"], "answer_ids": ids,
                    "candidate_plan_sha256": digest(args.plan), "rubrics_version": splits["rubrics_version"],
                    "model_by_role": model_by_role, "purpose": "annotation assistance and evaluation only",
                    "generation_config": {"thinking_level": "low", "max_output_tokens": 2400},
                    "prompt_versions": {"first": "annotator-v1", "second": "reviewer-v1+annotator-v1"},
                    "prompt_sha256": {k: sha256(p.encode()).hexdigest() for k, p in PROMPTS.items()},
                    "schema_sha256": digest(HERE / "annotation-schema.json"),
                    "catalog_sha256": {name: digest(Path(catalog.DATA_DIR) / name)
                                       for name in ("questions.json", "misconceptions.json", "skills.json")}}
        manifest = args.output / "run.json"
        if manifest.exists() and read_json(manifest) != metadata:
            raise ValueError("Run inputs changed. Use a new output directory")
        if not manifest.exists():
            write_json(manifest, metadata)
        if args.reuse_reviewer:
            reuse_reviewer(args.reuse_reviewer, args.output / "events.jsonl", metadata)
        result = process(args, client, items, model_by_role, args.output / "events.jsonl")
        print(result)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        if type(error) in (ValueError, FileExistsError):
            print(type(error).__name__ + ": " + str(error))
        else:
            print(type(error).__name__, getattr(error, "code", None))
        raise SystemExit(1) from None
