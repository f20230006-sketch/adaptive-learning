import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / folder) for folder in ("model", "research", "dataset/scripts")]

from exploratory_teacher import input_rows, inspect_teacher
from summarize_v2 import grade_metrics


def test_teacher_inputs_exclude_heldout_rows_and_rubric_bounds_are_checked():
    eligible = list(input_rows())
    assert {row["split"] for row, _, _ in eligible} == {"train", "dev"}
    row, question, prompt = eligible[0]
    size = len(question["expected_concepts"])
    score = inspect_teacher(json.dumps({"r": "2" * size, "m": -1, "x": 0},
                                      separators=(",", ":")), question, prompt)
    assert score["correctness"] == 1.0
    with pytest.raises(ValueError, match="rubric bounds"):
        inspect_teacher('{"r":"0","m":99,"x":0}', question, prompt)


def test_abstentions_stay_in_denominator():
    reference = {"coverage": ["met", "met"], "misconceptions": [], "adversarial": False}
    good = {"validJsonObject": True, "validSchema": True, "groundedQuoteCheck": True,
            "rawResponse": '{"concepts":[{"status":"met"},{"status":"met"}]}',
            "usage": {"completion_tokens": 15}}
    rejected = {"validJsonObject": True, "validSchema": True, "groundedQuoteCheck": False}
    data = [
        {"reference": reference, "style": "grounded-schema", "elapsed_ms": 200, "attempts": [good],
         "prediction": {"correctness": 1.0, "misconceptions": []}},
        {"reference": reference, "style": "grounded-schema", "elapsed_ms": 600, "attempts": [rejected, rejected]},
    ]
    summary = grade_metrics(data)
    assert summary["accepted"] == 1
    assert summary["schema_first"] == 2
    assert summary["quote_check_accepted"] == 1
    assert summary["mae_with_failure_penalty"] == .5
    assert summary["concept_matches"] == 2
    assert summary["concepts"] == 4
