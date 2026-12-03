import csv
import importlib
import json
from pathlib import Path
import sys
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dataset/scripts"))
release = importlib.import_module("release_intake")


def fixture_return(tmp_path, name, answer, rubric_edit=False, tail=""):
    questions, labels, _ = release.catalog.load_catalog()
    question = questions[answer["question_id"]]
    header = ["answer_id", "question", "expected_concepts", "allowed_misconceptions",
              "learner_answer", "concept_1_status", "concept_2_status", "concept_3_status",
              "concept_4_status", "correctness", "misconceptions", "evidence", "cap"]
    frozen = release.frozen_packet_rows()[answer["answer_id"]]
    cells = [frozen.get(key, "") for key in header]
    count = len(question["expected_concepts"])
    fields = dict(zip(header, cells))
    for index in range(count):
        fields[header[5 + index]] = "not_met"
    fields.update(correctness="0", evidence="Test-only mock evidence " + tail, cap="none")
    if rubric_edit:
        fields["expected_concepts"] = "Changed rubric"
    packet = tmp_path / f"{name}.html"
    data = {"id": f"{name}-primary", "header": header, "rows": [{"id": cells[0], "answer": cells[4], "csv": cells}]}
    packet.write_text('<script id="packet" type="application/json">' + json.dumps(data) + "</script>", encoding="utf8")
    returned = tmp_path / f"{name}{tail}.csv"
    with returned.open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, header)
        writer.writeheader()
        writer.writerow(fields)
    return returned, packet


def test_legacy_packet_match_and_exposure(tmp_path):
    answer = next(r for r in release.candidates().values() if r["split"] == "dev")
    identity = answer["answer_id"]
    plan = {identity: {"primary": "krish", "secondary": "karishma"}}
    vault = tmp_path / "private"
    first, packet = fixture_return(tmp_path, "krish", answer)
    second, second_packet = fixture_return(tmp_path, "karishma", answer)
    assert release.reconcile(plan, [packet, second_packet])["distinct_overlaps"]["krish"] == 1
    stored = release.archive_return(first, packet, "krish", "none", vault)
    assert (vault / ("krish-" + stored["csv_sha256"]) / "submission.csv").read_bytes() == first.read_bytes()
    release.archive_return(second, second_packet, "karishma", "peer", vault)
    observed, status = release.status(plan, vault)
    assert (identity, "krish") in observed
    assert status["missing"]["karishma"] == [identity]
    with pytest.raises(FileExistsError):
        release.archive_return(first, packet, "krish", "none", vault)
    duplicate, _ = fixture_return(tmp_path, "krish", answer, tail="duplicate")
    release.archive_return(duplicate, packet, "krish", "none", vault)
    observed, status = release.status(plan, vault)
    assert not observed
    assert len(status["duplicates"]) == 1


def test_reference_freeze_requires_independent_approval(tmp_path):
    answer = next(r for r in release.candidates().values() if r["split"] == "dev")
    identity = answer["answer_id"]
    vault = tmp_path / "private"
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({identity: {"primary": "krish", "secondary": "karishma"}}))
    bad, packet = fixture_return(tmp_path, "krish", answer, rubric_edit=True)
    with pytest.raises(ValueError, match="rubric"):
        release.archive_return(bad, packet, "krish", "none", vault)
    assert len(list(vault.glob("*/submission.csv"))) == 1
    digests = {}
    for name in ("krish", "karishma"):
        returned, packet = fixture_return(tmp_path, name, answer)
        digests[name] = release.archive_return(returned, packet, name, "none", vault)["csv_sha256"]
    question = release.catalog.load_catalog()[0][answer["question_id"]]
    decision = {"answer_id": identity, "rubric": "rubrics-v1", "status": "approved",
                "adjudicator": "krish", "approved_on": "2026-12-08", "rationale": "Test fixture",
                "review_csv_sha256": digests, "answer_sha256": release.text_hash(answer),
                "gold": {"correctness": 0, "concept_coverage": ["not_met"] * len(question["expected_concepts"]),
                         "cap": "none", "misconceptions": [], "skills_demonstrated": [],
                         "skills_missing": [], "evidence": "Test fixture"}}
    approvals = tmp_path / "approvals.json"
    destination = tmp_path / "approved.jsonl"
    approvals.write_text(json.dumps([decision]))
    with pytest.raises(ValueError, match="independent"):
        release.freeze(plan, vault, approvals, destination)
    assert not destination.exists()
    decision["adjudicator"] = "yuvaraj"
    approvals.write_text(json.dumps([decision]))
    assert release.freeze(plan, vault, approvals, destination)["frozen"] == 1
    assert json.loads(destination.read_text())["gold"]["source"] == "adjudicated-blind-human"

    release.report(plan, vault, tmp_path / "status", destination)
    status = json.loads((tmp_path / "status/status.json").read_text(encoding="utf8"))
    assert status["approved_references"] == 1
    assert status["adjudication_status"][identity] == "approved"
