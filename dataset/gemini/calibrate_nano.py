"""Resume the exact V4 GPT-5 nano calibration with a conservative spend guard."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from annotation import CORPUS_HASH, HERE, PROMPTS, SCHEMA, calibration, catalog, corpus, digest, payload, strict_json, validated
from annotate_gemini import append_event, read_events, read_json, run_lock, write_json
from openai_one_case import AID, OUTPUT_CAP

MODEL = "gpt-5-nano-2025-08-07"
# Integer nanodollars. The 8,000-byte body plus 2,000 input tokens for framing,
# and 1,024 output tokens at standard rates, remain under this reservation.
RESERVE_NANOUSD = 1_000_000
MAX_NANOUSD = 100_000_000
RECOVERY_CAP = 2048
RECOVERY_RESERVE_NANOUSD = 1_400_000


def eligible_history(events, budget, reservation=RESERVE_NANOUSD):
    charged = sum(e.get("reservation_nano_usd", RESERVE_NANOUSD) for e in events if e["event"] == "request")
    return charged + reservation <= budget


def request(item, key, output_cap):
    data = json.dumps({"model": MODEL, "store": False, "reasoning": {"effort": "low"},
                       "instructions": PROMPTS["first"], "input": json.dumps(item, ensure_ascii=False),
                       "max_output_tokens": output_cap,
                       "text": {"format": {"type": "json_schema", "name": "adaptivegen_annotation",
                                           "strict": True, "schema": SCHEMA}}}).encode()
    if len(data) > 8000:
        raise ValueError("Request exceeds the price-guarded text size")
    with urlopen(Request("https://api.openai.com/v1/responses", data=data,
                        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}),
                 timeout=75) as result:
        return json.load(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("prior", type=Path)
    parser.add_argument("--budget-usd", type=float, required=True)
    parser.add_argument("--max-attempts", type=int, default=2, choices=(1, 2, 3))
    parser.add_argument("--resume-after-rate-limit", action="store_true")
    parser.add_argument("--recover-truncation", action="store_true",
                        help="Retry output-limit failures once using the identical prompt and a larger cap")
    args = parser.parse_args()
    if not 0 < args.budget_usd <= .10 or not os.environ.get("OPENAI_API_KEY"):
        parser.error("Set OPENAI_API_KEY and a positive authorized budget up to $0.10")
    budget = min(MAX_NANOUSD, int(args.budget_usd * 1e9))
    rows = corpus()
    ids = calibration(rows)
    questions, labels, _ = catalog.load_catalog()
    previous = read_events(args.prior)
    old = next(e for e in previous if e["event"] == "response" and "annotation" in e)
    if (old["answer_id"] != AID or old["split"] != "dev" or old["dataset_sha256"] != CORPUS_HASH
            or old["schema_sha256"] != digest(HERE / "annotation-schema.json") or old["model_served"] != MODEL
            or old["prompt_version"] != "annotator-v1" or old["output_cap"] != OUTPUT_CAP):
        raise ValueError("Prior response is incompatible")
    manifest = {"model_snapshot": MODEL, "answer_ids": ids, "dataset_sha256": CORPUS_HASH,
                "prompt_sha256": sha256(PROMPTS["first"].encode()).hexdigest(),
                "schema_sha256": old["schema_sha256"], "prior_response_sha256": digest(args.prior),
                "input_price_usd_million": .05, "output_price_usd_million": .40,
                "output_cap": OUTPUT_CAP, "reservation_nano_usd": RESERVE_NANOUSD}
    with run_lock(args.output):
        log, config = args.output / "events.jsonl", args.output / "run.json"
        if config.exists() and read_json(config) != manifest:
            raise ValueError("Use a new run directory if configuration changes")
        if not config.exists():
            write_json(config, manifest)
        if log.exists():
            with log.open("rb+") as stream:
                raw = stream.read()
                if raw and not raw.endswith(b"\n"):
                    stream.truncate(raw.rfind(b"\n") + 1)
        events = read_events(log)
        if not events:
            append_event(log, {**old, "reused": True})
            events = read_events(log)
        if events[-1].get("http_status") == 429 and not args.resume_after_rate_limit:
            print("Rate limit reached previously. Resume only after checking the quota.")
            return
        latest = {e["answer_id"]: e for e in events if e["event"] == "response"}
        attempts = Counter(e["answer_id"] for e in events if e["event"] == "request")
        for aid in ids:
            previous = latest.get(aid)
            recover = args.recover_truncation and bool(previous) and (
                previous.get("incomplete_details") or {}).get("reason") == "max_output_tokens"
            if (previous and not recover) or attempts[aid] >= args.max_attempts:
                continue
            output_cap = RECOVERY_CAP if recover else OUTPUT_CAP
            reservation = RECOVERY_RESERVE_NANOUSD if recover else RESERVE_NANOUSD
            if not eligible_history(events, budget, reservation):
                print("Spending reservation reached; checkpoint preserved.")
                return
            item = payload(rows[aid], questions, labels)
            if attempts[aid]:
                time.sleep(min(8, 2 ** attempts[aid]))
            entry = {"event": "request", "answer_id": aid, "attempt": attempts[aid] + 1,
                     "reservation_nano_usd": reservation, "output_cap": output_cap}
            append_event(log, entry)
            events.append(entry)
            started = time.perf_counter()
            try:
                body = request(item, os.environ["OPENAI_API_KEY"], output_cap)
            except (HTTPError, URLError, TimeoutError) as error:
                code = getattr(error, "code", None)
                error_details = None
                if isinstance(error, HTTPError):
                    try:
                        provider = json.loads(error.read()).get("error", {})
                        error_details = {k: provider[k] for k in ("code", "type") if provider.get(k)}
                    except (ValueError, OSError):
                        pass
                append_event(log, {"event": "api_error", "answer_id": aid, "http_status": code,
                                   "error_type": type(error).__name__, "provider_error": error_details,
                                   "elapsed_seconds": round(time.perf_counter() - started, 3)})
                if code in (400, 401, 403, 404, 429):
                    print("Provider stopped run", code)
                    return
                continue
            raw = "".join(c["text"] for o in body.get("output", []) for c in o.get("content", [])
                          if c.get("type") == "output_text")
            usage = body.get("usage", {})
            # $0.05 and $0.40 per million tokens, ignoring lower cached pricing.
            cost_nano = usage.get("input_tokens", 0) * 50 + usage.get("output_tokens", 0) * 400 if usage else None
            trace = {"event": "response", "answer_id": aid, "status": body.get("status"),
                     "output_cap": output_cap,
                     "model_served": body.get("model"), "usage": usage, "response_text": raw,
                     "elapsed_seconds": round(time.perf_counter() - started, 3),
                     "incomplete_details": body.get("incomplete_details"), "estimated_cost_nano_usd": cost_nano}
            try:
                if trace["model_served"] != MODEL or trace["status"] != "completed":
                    raise ValueError("Unexpected model snapshot or incomplete provider response")
                trace["annotation"] = validated(strict_json(raw), item)
            except ValueError as error:
                trace["validation_error"] = str(error)
            append_event(log, trace)
            if cost_nano is not None and cost_nano > reservation:
                print("Observed request exceeded its reservation. Stopped.")
                return
            time.sleep(.5)


if __name__ == "__main__":
    main()
