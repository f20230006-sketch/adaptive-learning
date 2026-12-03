import importlib
from pathlib import Path
import re
import sys
import textwrap

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dataset/scripts"))

prompt = importlib.import_module("grader_prompt")
data = importlib.import_module("unified_dataset")


def test_prompt_v2_matches_java():
    java = (ROOT / "backend/src/main/java/com/adaptivelearning/model/ChatCompletionsModelGateway.java").read_text()
    match = re.search(r'PROMPT_V2_INSTRUCTIONS = """\n(.*?)"""', java, re.DOTALL)
    assert match
    assert textwrap.dedent(match.group(1)).rstrip() + "\n" == prompt.ASSESSMENT_INSTRUCTIONS


def test_model_parser_rejects_decorations_on_first_attempt():
    raw = '{"correctness": 1}'
    assert prompt.parse_response(raw) == {"correctness": 1}
    assert prompt.parse_response('```json\n' + raw + '\n```') is None
    assert prompt.parse_response('```json\n' + raw + '\n```', retry=True) == {"correctness": 1}
    assert prompt.parse_response('prefix ' + raw, retry=True) is None
    assert prompt.parse_response('{"correctness": 1, "correctness": 0}') is None
    assert prompt.parse_response('{"correctness": NaN}') is None


def test_historical_answers_and_length_probe_are_separate():
    frozen, team, probe = data.datasets()
    candidates = data.candidates()
    assert (len(frozen), len(team), len(probe), len(candidates)) == (441, 461, 20, 461)
    assert all(candidates[answer] == row for answer, row in frozen.items())
    assert not set(frozen) & set(probe)
    assert all(row["split"] == "test_probe" for row in probe.values())
