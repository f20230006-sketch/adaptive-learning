"""One explicitly authorized low-cost OpenAI connectivity and annotation comparison."""
import argparse
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from annotation import CORPUS_HASH, HERE, PROMPTS, SCHEMA, calibration, catalog, corpus, digest, payload, strict_json, validated
from annotate_gemini import append_event

MODEL = "gpt-5-nano"
AID = "a_q_ml_basics_003_009"
OUTPUT_CAP = 1024


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--authorize-one-paid-request", action="store_true")
    args = parser.parse_args()
    if not args.authorize_one_paid_request or not os.environ.get("OPENAI_API_KEY"):
        parser.error("A one-request budget authorization and OPENAI_API_KEY are required")
    rows = corpus()
    questions, labels, _ = catalog.load_catalog()
    assert AID in calibration(rows)
    item = payload(rows[AID], questions, labels)
    data = json.dumps({"model": MODEL, "store": False, "reasoning": {"effort": "low"},
                       "instructions": PROMPTS["first"], "input": json.dumps(item, ensure_ascii=False),
                       "max_output_tokens": OUTPUT_CAP,
                       "text": {"format": {"type": "json_schema", "name": "adaptivegen_annotation",
                                           "strict": True, "schema": SCHEMA}}}).encode()
    if len(data) > 8000:
        raise ValueError("Request exceeds the one-case text budget")
    with args.output.open("x", encoding="utf8"):
        pass
    meta = {"answer_id": AID, "model_requested": MODEL, "split": "dev", "dataset_sha256": CORPUS_HASH,
            "schema_sha256": digest(HERE / "annotation-schema.json"), "prompt_version": "annotator-v1",
            "output_cap": OUTPUT_CAP, "authorized_max_usd": .01, "purpose": "one-case diagnostic comparison"}
    append_event(args.output, {**meta, "event": "request"})
    start = time.perf_counter()
    try:
        with urlopen(Request("https://api.openai.com/v1/responses", data=data,
                            headers={"Authorization": "Bearer "+os.environ["OPENAI_API_KEY"],
                                     "Content-Type": "application/json"}), timeout=60) as result:
            body = json.load(result)
    except (HTTPError, URLError, TimeoutError) as error:
        append_event(args.output, {**meta, "event": "api_error", "http_status": getattr(error, "code", None),
                                   "error_type": type(error).__name__})
        print("The single request failed. No retry was sent.")
        return
    raw = "".join(c["text"] for output in body.get("output", []) for c in output.get("content", [])
                  if c.get("type") == "output_text")
    usage = body.get("usage", {})
    cost = (usage.get("input_tokens", 0) * .05 + usage.get("output_tokens", 0) * .40) / 1e6 if usage else None
    # Retain the model's answer, status and token counters. Exclude account and HTTP metadata.
    trace = {**meta, "event": "response", "status": body.get("status"), "model_served": body.get("model"),
             "elapsed_seconds": round(time.perf_counter() - start, 3), "usage": usage,
             "estimated_standard_usd": cost, "response_text": raw}
    try:
        trace["annotation"] = validated(strict_json(raw), item)
    except ValueError as error:
        trace["validation_error"] = str(error)
    append_event(args.output, trace)
    print(json.dumps({k: trace.get(k) for k in ("status", "model_served", "usage", "estimated_standard_usd",
                                               "elapsed_seconds", "validation_error")}))
    print("Validated:", "annotation" in trace)


if __name__ == "__main__":
    main()
