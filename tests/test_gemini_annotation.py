"""Regression tests for the V4 sidecar and fail-closed selectors."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dataset/gemini"))
import annotation
import annotate_gemini as cli
from audit_run import compare, disagreement


def item():
    rows = annotation.corpus()
    questions, labels, _ = annotation.catalog.load_catalog()
    return annotation.payload(rows["a_q_ml_basics_003_001"], questions, labels)


def grade(sample):
    return {"answer_id": sample["answer_id"], "question_id": sample["question_id"],
            "concepts": [{"id": c["id"], "judgment": "not_met", "quote": ""} for c in sample["concepts"]],
            "misconceptions": [], "factual_errors": [], "ambiguity_flags": [],
            "justification": "Test fixture only", "human_review": False}


def test_development_isolation_and_selection():
    rows = annotation.corpus()
    ids = annotation.calibration(rows)
    assert len(ids) == 17
    assert all(rows[aid]["split"] == "dev" and rows[aid]["source"] == "llm_generated" for aid in ids)
    assert {rows[aid]["category"] for aid in ids} == set(annotation.catalog.CATEGORIES)
    assert not annotation.eligible({**rows[ids[0]], "split": "test_seen"})
    assert not annotation.eligible({**rows[ids[0]], "learner_answer": "test@example.test"})


def test_scoring_ties_caps_and_quotes():
    sample = item()
    a = grade(sample)
    first = sample["candidate_answer"].split(",")[0]
    a["concepts"][0].update(judgment="partial", quote=first)
    assert annotation.validated(a, sample)["correctness"] == 0
    for c in a["concepts"]:
        c.update(judgment="met", quote=first)
    assert annotation.validated(a, sample)["correctness"] == 1
    a["factual_errors"].append({"quote": first, "explanation": "Fixture."})
    assert annotation.validated(a, sample)["correctness"] == .75
    a["misconceptions"].append({"id": sample["allowed_misconceptions"][0]["id"], "quote": first})
    assert annotation.validated(a, sample)["correctness"] == .5
    a["concepts"][1]["quote"] = "borrowed rubric but absent in answer"
    with pytest.raises(ValueError, match="exact learner span"):
        annotation.validated(a, sample)


def test_strict_ids_ambiguity_and_json():
    sample = item()
    a = grade(sample)
    a["concepts"].reverse()
    with pytest.raises(ValueError, match="in order"):
        annotation.validated(a, sample)
    a = grade(sample)
    a["ambiguity_flags"] = ["other"]
    with pytest.raises(ValueError, match="referred"):
        annotation.validated(a, sample)
    with pytest.raises(ValueError, match="Duplicate"):
        annotation.strict_json('{"answer_id":"first","answer_id":"second"}')


def test_independent_signatures_and_empty_human_metrics():
    sample = item()
    a = annotation.validated(grade(sample), sample)
    b = deepcopy(a)
    b["ambiguity_flags"] = ["other"]
    assert disagreement(a, b) == ["ambiguity"]
    assert compare({sample["answer_id"]: a}, {})["mae"] is None


def test_free_catalog_control():
    listed = [{"name": "models/gemini-3.5-flash-lite", "actions": ["generateContent"]}]
    picked = cli.approved_models(listed, None, None)
    assert picked == {"first": "gemini-3.5-flash-lite", "second": "gemini-3.5-flash-lite"}
    with pytest.raises(ValueError, match="documented free-tier"):
        cli.approved_models(listed, "gemini-unlisted", None)


def test_rate_stop_and_resume_counts(tmp_path, monkeypatch):
    sample = item()
    args = SimpleNamespace(max_requests=4, delay=1, retries=2, resume_after_rate_limit=False)
    steps, path = [], tmp_path / "events.jsonl"
    monkeypatch.setattr(cli.time, "sleep", lambda _: None)
    class RateLimit(Exception):
        code = 429
        message = "quota"
    def fake(_client, payload, role, _model):
        steps.append(role)
        if steps == ["first", "second"]:
            raise RateLimit()
        return {}, __import__("json").dumps(grade(payload))
    monkeypatch.setattr(cli, "generate", fake)
    role_map = {"first": "test-fixture", "second": "test-fixture"}
    assert cli.process(args, object(), [sample], role_map, path) == "rate_limited"
    assert cli.process(args, object(), [sample], role_map, path) == "rate_limited"
    args.resume_after_rate_limit = True
    assert cli.process(args, object(), [sample], role_map, path) == "processed"
    assert steps == ["first", "second", "second"]
    assert len([e for e in cli.read_events(path) if e["event"] == "validated"]) == 2


def test_partial_jsonl_tail_recovery(tmp_path, monkeypatch):
    sample = item()
    path = tmp_path / "events.jsonl"
    for record in [{"event":"request","answer_id":sample["answer_id"],"role":"first"}]:
        cli.append_event(path, record)
    with path.open("ab") as f:
        f.write(b'{"interrupted":')
    assert len(cli.read_events(path)) == 1
    monkeypatch.setattr(cli.time, "sleep", lambda _: None)
    monkeypatch.setattr(cli, "generate", lambda *_: ({}, __import__("json").dumps(grade(sample))))
    args = SimpleNamespace(max_requests=3, delay=1, retries=2, resume_after_rate_limit=False)
    assert cli.process(args, object(), [sample], {"first":"test-fixture"}, path) == "processed"
    assert [x["event"] for x in cli.read_events(path)] == ["request","request","validated"]


def test_heldout_train_gate():
    rows = annotation.corpus()
    aid = next(aid for aid, row in rows.items() if row["split"] == "train" and annotation.eligible(row))
    plan = {"dataset_sha256": annotation.CORPUS_HASH, "answer_ids": [aid], "split": "train",
            "external_approval": "approved synthetic content", "approved_by": "fixture"}
    with pytest.raises(ValueError, match="blind calibration"):
        cli.check_plan(plan, rows, SimpleNamespace(calibration_approval=None))
