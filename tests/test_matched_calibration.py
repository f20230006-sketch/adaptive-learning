from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dataset/gemini"))
from audit_training_isolation import audit
from calibrate_nano import eligible_history
from matched_report import discrepancy, output_structure


def test_openai_guard_counts_failed_and_recovery_reservations():
    requests = [{"event":"request", "reservation_nano_usd":1_000_000},
                {"event":"api_error", "status":503},
                {"event":"request", "reservation_nano_usd":1_400_000}]
    assert eligible_history(requests, 3_400_000)
    assert not eligible_history(requests, 3_400_000, 1_400_000)
    assert not eligible_history(requests, 2_400_000)


def test_missing_fields_do_not_become_agreements():
    a = {"case": {"correctness":.5, "misconceptions": {"label"}, "concept": ("met",)}}
    b = {"case": {"correctness":.75, "misconceptions": set()}}
    result = discrepancy(a,b)
    assert result["fields"]["correctness"] == {"n":1,"exact":0}
    assert result["fields"]["concept"] is None
    assert result["mean_absolute_score_difference"] == .25


def test_structure_separates_valid_json_from_schema():
    assert output_structure({"response_text": "partial{"}) == (False,False)
    assert output_structure({"response_text": "{}"}) == (True,False)


def test_new_pilot_preserves_strict_isolation():
    counts = audit()
    assert counts["strict_train_answer_count"] == 0
    assert len(counts["exact_train_seen_question_intersection"]) == 22
    assert not counts["exact_train_unseen_question_intersection"]
    assert counts["new_train_only_answers"] == 8
    assert len(counts["new_train_only_question_ids"]) == 4
    assert counts["new_train_only_human_validated_targets"] == 0
