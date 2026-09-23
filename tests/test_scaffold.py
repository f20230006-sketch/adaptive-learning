import json
from pathlib import Path

from backend.app.main import health


def test_health() -> None:
    assert health() == {"status": "ok"}


def test_starter_data_references_known_skills() -> None:
    root = Path(__file__).resolve().parents[1] / "data"
    skills = json.loads((root / "skills.json").read_text(encoding="utf-8"))["skills"]
    questions = json.loads((root / "questions.json").read_text(encoding="utf-8"))["questions"]
    skill_ids = {skill["id"] for skill in skills}
    assert questions
    assert all(question["skill"] in skill_ids for question in questions)
