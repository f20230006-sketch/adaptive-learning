# Adaptive Learning

A semester project exploring whether GenAI can assess a learner's Machine Learning fundamentals, identify misconceptions, and choose targeted questions and teaching interventions. The planned loop is **assess → estimate skills → identify gaps → teach → reassess → update**.

The repository is an initial scaffold. The API currently exposes a health check; the adaptive learning features are assigned in [docs/TASKS.md](docs/TASKS.md). The source project plan is in [docs/project-plan.docx](docs/project-plan.docx).

## Structure

```text
backend/app/          FastAPI entry point and future learning modules
frontend/             Streamlit learner interface
data/                 Versioned skill graph and question bank
tests/                Automated tests
docs/                 Project plan, architecture, and team tasks
```

## Run locally

Requires Python 3.11 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn backend.app.main:app --reload
```

In another terminal, run `streamlit run frontend/app.py`. The API is at `http://127.0.0.1:8000`; interactive API docs are at `/docs`.

Run `python -m pytest` for tests. Copy `.env.example` to `.env` before adding an LLM integration. Never commit real API keys or learner data.

## Scope

Start with 10–15 ML skills, a reviewed question bank, free-form responses, structured LLM evaluation, a simple learner model, adaptive selection, personalized teaching, and reassessment. Compare against random and fixed question sequences. Advanced tracing methods and automatic question generation are stretch goals.
