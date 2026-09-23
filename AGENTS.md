# Repository Guidelines

## Project Structure

`backend/app/` contains the FastAPI service, `frontend/` the Streamlit interface, `data/` the skill graph and question bank, `tests/` automated checks, and `docs/` the source plan, architecture, and team assignments. Keep assessment, evaluation, learner modeling, selection, and teaching as separate modules as they are implemented.

## Development Commands

Create a Python 3.11+ environment with `python -m venv .venv`, activate it, and run `python -m pip install -r requirements.txt`. Start the API with `uvicorn backend.app.main:app --reload` and the UI with `streamlit run frontend/app.py`. Run checks with `python -m pytest`.

## Style and Testing

Use four-space indentation, Python type hints for public functions, `snake_case` for modules/functions/fields, and stable IDs such as `q_supervised_001` for questions. Keep LLM output validation separate from deterministic learner updates. Name tests `test_*.py`; add tests for each state update, selection rule, and malformed evaluation response. Do not require network access for unit tests.

## Commits and Pull Requests

Use short, imperative commit subjects. In pull requests, describe behavior and affected modules, link the relevant task or plan section, report tests or evaluation results, and include UI screenshots when relevant. The repository starts with an initial commit, so no older convention exists.

## Security and Project Scope

Keep provider keys in `.env` and out of Git; `.env.example` lists configuration names. Do not commit identifiable learner responses. Focus on ML fundamentals and the working assess → estimate → teach → reassess loop. Treat advanced learner models and automatic question generation as stretch goals.
