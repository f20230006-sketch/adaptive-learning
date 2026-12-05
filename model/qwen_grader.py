"""Train, reload and serve the AdaptiveGen Qwen3 grader on a local NVIDIA GPU."""
import argparse
import hashlib
import json
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dataset" / "scripts"))
import catalog

BASE = "Qwen/Qwen3-1.7B"
REVISION = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
FIXTURES = Path(__file__).with_name("provisional_smoke.json")
TARGET_FIELDS = ("correctness", "skills_demonstrated", "skills_missing", "misconceptions", "evidence")


def assessment_prompt():
    gateway = ROOT / "backend/src/main/java/com/adaptivelearning/model/ChatCompletionsModelGateway.java"
    source = gateway.read_text(encoding="utf-8")
    # Match Java text-block indentation, including its final line break.
    match = re.search(r'ASSESSMENT_INSTRUCTIONS = """\n(.*?)\n            """;', source, re.S)
    return "\n".join(line.removeprefix(" " * 12) for line in match[1].split("\n")) + "\n"


def problem_messages(question, answer, skills, misconceptions):
    allowed = {question["skill"]}
    pending = list(allowed)
    while pending:
        for prereq in skills[pending.pop()]["prerequisites"]:
            if prereq not in allowed:
                allowed.add(prereq)
                pending.append(prereq)
    rubric = {
        "prompt_version": "prompt-v1",
        "question": question["question"], "target_skill": question["skill"],
        "expected_concepts": question["expected_concepts"], "allowed_skill_ids": sorted(allowed),
        "allowed_misconceptions": [
            {key: label[key] for key in ("id", "name", "description")}
            for label in catalog.allowed_misconceptions(question, misconceptions)
        ],
        "learner_answer": answer,
    }
    return [{"role": "system", "content": assessment_prompt()},
            {"role": "user", "content": json.dumps(rubric, ensure_ascii=False, separators=(",", ":"))}]


def examples(provisional, source=None):
    questions, misconceptions, splits = catalog.load_catalog()
    skill_data = json.loads((Path(catalog.DATA_DIR) / "skills.json").read_text(encoding="utf-8"))
    skills = {row["id"]: row for row in skill_data["skills"]}
    if provisional:
        rows = []
        for split, qid, answer, correctness, labels, evidence in json.loads(FIXTURES.read_text()):
            skill = questions[qid]["skill"]
            rows.append({
                "split": split, "question_id": qid, "learner_answer": answer,
                "gold": {"correctness": correctness,
                         "skills_demonstrated": [skill] if correctness >= .75 else [],
                         "skills_missing": [skill] if correctness < .75 else [],
                         "misconceptions": labels, "evidence": evidence},
            })
    else:
        parsed = [row for _, row, _ in catalog.read_answers(source)]
        if not parsed or any(row is None for row in parsed):
            raise ValueError("Provide a valid answers JSONL file")
        rows = [row for row in parsed if row["split"] in {"train", "dev"}]
    partitions = {"train": [], "dev": []}
    for row in rows:
        qid, split = row["question_id"], row["split"]
        if split not in splits["row_splits_allowed"][splits["questions"][qid]]:
            raise ValueError(f"Inconsistent split for {qid}")
        gold = row["gold"]
        if not provisional and (not gold or gold.get("source") != "adjudicated-blind-human"
                                or not row["labels"] or not row["adjudicated"]):
            raise ValueError("Genuine, approved train and dev labels are required. Use --provisional for smoke only.")
        question = questions[qid]
        if not set(gold["misconceptions"]) <= {m["id"] for m in catalog.allowed_misconceptions(question, misconceptions)}:
            raise ValueError(f"Disallowed misconception label for {qid}")
        messages = problem_messages(question, row["learner_answer"], skills, misconceptions)
        target = {key: gold[key] for key in TARGET_FIELDS}
        partitions[split].append({
            "question_id": qid, "task": "ASSESS",
            "messages": messages + [{"role": "assistant", "content": json.dumps(target, ensure_ascii=False)}],
        })
    if not all(partitions.values()):
        raise ValueError("Both train and development partitions must contain cases")
    return partitions


def load_model(adapter=None, training=False):
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA was not available to PyTorch")
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    tokenizer = AutoTokenizer.from_pretrained(BASE, revision=REVISION, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(BASE, revision=REVISION, local_files_only=True,
                                                dtype=dtype, attn_implementation="sdpa").to("cuda")
    if adapter:
        model = PeftModel.from_pretrained(model, adapter)
    if not training:
        model.eval()
    return model, tokenizer, dtype


def encode(tokenizer, messages, limit):
    common = {"tokenize": False, "enable_thinking": False}
    prompt = tokenizer.apply_chat_template(messages[:-1], add_generation_prompt=True, **common)
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    target = tokenizer.encode(messages[-1]["content"] + tokenizer.eos_token, add_special_tokens=False)
    if len(prompt_ids) + len(target) > limit:
        raise ValueError(f"Example exceeds the {limit}-token training limit")
    return {"input_ids": prompt_ids + target, "labels": [-100] * len(prompt_ids) + target}


def train(args):
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import DataCollatorForSeq2Seq, Trainer, TrainingArguments, set_seed
    source = args.synthetic_labels or (FIXTURES if args.provisional else args.answers)
    partitions = synthetic_examples(source) if args.synthetic_labels else examples(args.provisional, source)
    if args.output.exists() and not args.resume:
        raise FileExistsError(f"{args.output} already exists. Use --resume or a new output directory.")
    args.output.mkdir(parents=True, exist_ok=True)
    set_seed(args.seed)
    model, tokenizer, dtype = load_model(training=True)
    model.config.use_cache = False
    model = get_peft_model(model, LoraConfig(
        r=args.rank, lora_alpha=2 * args.rank, lora_dropout=.05, target_modules=["q_proj", "v_proj"],
        task_type="CAUSAL_LM"))
    model.print_trainable_parameters()
    encoded = {}
    for split, rows in partitions.items():
        (args.output / f"{split}.jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
        encoded[split] = [encode(tokenizer, row["messages"], args.sequence_length) for row in rows]
    options = TrainingArguments(
        output_dir=str(args.output / "checkpoints"),
        seed=args.seed, data_seed=args.seed, max_steps=args.steps, num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size, per_device_eval_batch_size=args.batch_size,
        gradient_accumulation_steps=args.accumulation, learning_rate=args.learning_rate, optim="adamw_torch",
        bf16=dtype == torch.bfloat16, fp16=dtype == torch.float16,
        gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
        logging_steps=1 if args.provisional else 10, save_strategy="epoch", eval_strategy="epoch",
        save_total_limit=2, report_to=[], dataloader_pin_memory=False,
        load_best_model_at_end=bool(args.synthetic_labels), metric_for_best_model="eval_loss",
    )
    trainer = Trainer(model=model, args=options, processing_class=tokenizer,
                      train_dataset=encoded["train"], eval_dataset=encoded["dev"],
                      data_collator=DataCollatorForSeq2Seq(tokenizer, pad_to_multiple_of=8))
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    result = trainer.train(resume_from_checkpoint=args.resume or None)
    evaluation = trainer.evaluate()
    trainer.save_model(str(args.output / "adapter"))
    metadata = {
        "base_model": BASE, "revision": REVISION, "provisional": bool(args.provisional or args.synthetic_labels),
        "synthetic_teacher_labels": bool(args.synthetic_labels), "lora_rank": args.rank,
        "prompt_version": "prompt-v1", "prompt_sha256": hashlib.sha256(assessment_prompt().encode()).hexdigest(),
        "source": source.name, "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "rows": {split: len(rows) for split, rows in partitions.items()},
        "seed": args.seed, "sequence_length": args.sequence_length, "options": {
            key: getattr(options, key) for key in ("max_steps", "num_train_epochs", "learning_rate",
                "per_device_train_batch_size", "gradient_accumulation_steps", "optim", "bf16", "fp16") },
        "trainable_parameters": model.get_nb_trainable_parameters()[0],
        "gpu": torch.cuda.get_device_name(), "peak_allocated_mib": torch.cuda.max_memory_allocated() / 2**20,
        "peak_reserved_mib": torch.cuda.max_memory_reserved() / 2**20, "duration_seconds": time.perf_counter()-start,
        "train": result.metrics, "development": evaluation, "history": trainer.state.log_history,
    }
    (args.output / "run.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def synthetic_examples(source):
    from exploratory_teacher import MARKER, input_rows, inspect_teacher
    eligible = {row["answer_id"]: (row, question, messages) for row, question, messages in input_rows()}
    partitions = {"train": [], "dev": []}
    seen = set()
    for line in source.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        aid = record["source_answer_id"]
        if aid in seen or aid not in eligible or record["provenance"] != MARKER or not record["accepted"]:
            raise ValueError(f"Duplicate, non-train/dev or unapproved synthetic record: {aid}")
        row, question, prompt = eligible[aid]
        messages = record["messages"]
        target = inspect_teacher(record["raw_response"], question, prompt)
        if (row["split"] != record["split"] or row["question_id"] != record["question_id"]
                or messages[:-1] != prompt or messages[-1]["role"] != "assistant"
                or json.loads(messages[-1]["content"]) != target):
            raise ValueError(f"Synthetic provenance or target does not match rubric: {aid}")
        partitions[row["split"]].append(record)
        seen.add(aid)
    if not all(partitions.values()):
        raise ValueError("Synthetic training requires nonempty train and development sets")
    return partitions


def generate(model, tokenizer, messages, maximum, schema=None):
    import torch
    text = tokenizer.apply_chat_template(messages, tokenize=False, enable_thinking=False,
                                         add_generation_prompt=True)
    tokens = tokenizer(text, return_tensors="pt", add_special_tokens=False).to("cuda")
    start = time.perf_counter()
    constraints = {}
    if schema:
        from lmformatenforcer import JsonSchemaParser
        from exploratory_teacher import prefix_constraint
        constraints["prefix_allowed_tokens_fn"] = prefix_constraint(tokenizer, JsonSchemaParser(schema))
    with torch.inference_mode():
        output = model.generate(**tokens, max_new_tokens=maximum, do_sample=False,
                                temperature=None, top_p=None, top_k=None, **constraints)
    input_count = tokens.input_ids.shape[-1]
    completion = output[0][input_count:]
    return tokenizer.decode(completion, skip_special_tokens=True).strip(), {
        "prompt_tokens": input_count, "completion_tokens": completion.shape[-1],
        "total_tokens": input_count + completion.shape[-1],
    }, round((time.perf_counter() - start) * 1000)


def run_predictions(args):
    model, tokenizer, _ = load_model(args.adapter)
    rows = examples(True)["dev"]
    with args.output.open("x", encoding="utf-8") as output:
        for row in rows:
            messages = row["messages"]
            raw, usage, latency = generate(model, tokenizer, messages[:-1], args.max_tokens)
            try:
                prediction = json.loads(raw)
            except json.JSONDecodeError:
                prediction = None
            output.write(json.dumps({
                "question_id": row["question_id"], "gold": json.loads(messages[-1]["content"]),
                "raw_response": raw, "parsed": prediction, "usage": usage, "latency_ms": latency,
                "model": "provisional-lora" if args.adapter else BASE,
            }, ensure_ascii=False) + "\n")
            output.flush()


def serve(args):
    model, tokenizer, _ = load_model(args.adapter)
    name = args.model_name or ("adaptivegen-provisional-lora" if args.adapter else BASE)

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, payload):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self.reply(200, {"status": "ok", "model": name, "revision": REVISION,
                             "decoding": "json-schema-capable"}) if self.path == "/health" \
                else self.reply(404, {"error": "Unknown route"})

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                self.reply(404, {"error": "Unknown route"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 65536:
                    raise ValueError("Invalid request size")
                body = json.loads(self.rfile.read(size))
                messages = body["messages"]
                if (body["model"] != name or not isinstance(messages, list) or len(messages) != 2
                        or [message["role"] for message in messages] != ["system", "user"]
                        or not all(isinstance(message["content"], str) for message in messages)):
                    raise ValueError("Invalid configured model or messages")
            except (ValueError, KeyError, TypeError):
                self.reply(400, {"error": "Invalid model request"})
                return
            try:
                format_spec = body.get("response_format") or {}
                schema = format_spec["json_schema"]["schema"] if format_spec.get("type") == "json_schema" else None
                raw, usage, latency = generate(model, tokenizer, messages, args.max_tokens, schema)
            except (KeyError, ValueError, RuntimeError):
                self.reply(503, {"error": "Local model generation failed"})
                return
            self.reply(200, {"model": name, "usage": usage, "latency_ms": latency,
                             "choices": [{"message": {"role": "assistant", "content": raw}}]})

    class LocalModelServer(HTTPServer):
        allow_reuse_address = False

    with LocalModelServer(("127.0.0.1", args.port), Handler) as server:
        print(f"Serving {name} on 127.0.0.1:{args.port}", flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    training = sub.add_parser("train")
    training.add_argument("output", type=Path)
    training.add_argument("--provisional", action="store_true")
    training.add_argument("--synthetic-labels", type=Path)
    training.add_argument("--rank", type=int, default=8)
    training.add_argument("--learning-rate", type=float, default=2e-4)
    training.add_argument("--answers", type=Path, default=ROOT / "dataset/answers.jsonl")
    training.add_argument("--seed", type=int, default=20261125)
    training.add_argument("--steps", type=int, default=-1)
    training.add_argument("--epochs", type=float, default=3)
    training.add_argument("--batch-size", type=int, default=1)
    training.add_argument("--accumulation", type=int, default=4)
    training.add_argument("--sequence-length", type=int, default=1536)
    training.add_argument("--resume", type=str)
    for name in ("predict", "serve"):
        operation = sub.add_parser(name)
        operation.add_argument("--adapter", type=Path)
        operation.add_argument("--max-tokens", type=int, default=384)
        if name == "predict":
            operation.add_argument("output", type=Path)
        else:
            operation.add_argument("--port", type=int, default=18731)
            operation.add_argument("--model-name")
    args = parser.parse_args()
    if args.command == "train" and args.provisional and args.synthetic_labels:
        parser.error("Select smoke fixtures or a separate synthetic label file")
    {"train": train, "predict": run_predictions, "serve": serve}[args.command](args)


if __name__ == "__main__":
    main()
