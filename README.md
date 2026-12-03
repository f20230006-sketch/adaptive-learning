# Adaptive Learning

## V2

Set `ASSESSMENT_POLICY=hybrid` to enable the frozen diagnostic–remediation selector. The default `original` selector remains available. The assessment start endpoint resumes an existing round. When the round ends, the next practice session retains lifetime estimates. Insights displays recent attempt scores.

The default grader remains `MODEL_ASSESSMENT_STYLE=original`. The exploratory `grounded` and `grounded-schema` modes validate per-concept judgments and exact learner spans before deriving the grade. Use schema mode only with a compatible inference provider. Start the pinned local Qwen server or configure a hosted gateway.

See [iteration 2 protocol](docs/ITERATION_2_PROTOCOL.md), [policy freeze](docs/ITERATION_2_FREEZE.md), and [handoff](docs/AGENT_HANDOFF.md). Exploratory labels are separate from the answer corpus. They establish neither expert agreement nor held-out accuracy.

A semester project exploring whether GenAI can assess Machine Learning fundamentals, detect misconceptions, and adapt questions and teaching. The planned loop is **assess → estimate skills → identify gaps → teach → reassess → update**.

The catalog is a 15-skill graph with 33 questions and 38 controlled misconception labels, frozen as `rubrics-v1`. The app supports adaptive selection, student accounts with saved progress, and a configurable generative model gateway for grading and hints. The dashboard shows assessment progress and a radar skill map. Teachers and reviewers see aggregates, and administrators assign roles. A GPU smoke run produced a provisional Qwen3 LoRA adapter. Approved-label training and final held-out comparison depend on the human-reviewed dataset. See [project status](docs/PROJECT_STATUS.md).

## Structure

```text
backend/                          Spring Boot API, catalog, assessment logic, tests
backend/src/main/resources/data/  Skill graph and pilot question bank
frontend/                         React + TypeScript + Vite interface, account views
dataset/                          Candidate corpus, audit and blind-review tools
model/                            Completion-only LoRA and local model service
research/                         Reproducible simulations, figures and packaging
docs/                             Architecture, model plan, hosting, tasks, proposal
```

## Run locally

Requires Java 17+, Maven 3.6.3+, Node 20.19+ (or 22.12+), and npm.

```powershell
cd backend
mvn spring-boot:run
```

In another terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to Spring Boot on port 8080. Run `mvn test` from `backend/`, and `npm run lint` plus `npm run build` from `frontend/`.

For the durable Windows demo, start a configured provider and run `./scripts/start-local-backend.ps1` from the repository root. Use `npm run dev -- --host 127.0.0.1 --strictPort` in `frontend/` and open `http://127.0.0.1:5173`. The demo uses file-backed H2. The Python research tools have six tests under `tests/`, run with `python -m pytest -q`.

## Configure the model

The app can start an assessment without model credentials, but grading and hints require an OpenAI-compatible chat-completions endpoint. Set environment variables **on the backend process** before starting it:

```powershell
$env:MODEL_API_URL = 'https://your-provider.example/v1/chat/completions'
$env:MODEL_NAME = 'your-model-name'
$env:MODEL_API_KEY = 'your-secret-key'
```

For a local endpoint without a key, leave `MODEL_API_KEY` unset. The gateway requests JSON and validates scores and skill IDs before learner state changes. It returns an error if the model is unavailable or produces malformed output; it never silently substitutes simulated grading. The authenticated API uses `POST /api/assessment/start` followed by `POST /api/assessment/answer`; learner state is kept on the server.

## Accounts and database

Local development uses an in-memory H2 database that resets on restart. For deployment, create a **Supabase Postgres** project and configure the backend with `JDBC_DATABASE_URL`, `DB_USER`, and `DB_PASSWORD` from its connection details. Use a `jdbc:postgresql://.../postgres?sslmode=require` URL. Never place these values in `VITE_` variables or commit them. Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` (12+ characters) on the backend to create the initial admin account. Students can register themselves; the admin assigns teacher, reviewer, and admin roles. See [docs/ACCOUNTS_AND_DATABASE.md](docs/ACCOUNTS_AND_DATABASE.md).

## Deployment

The current setup is **Cloudflare Workers static assets for the frontend** and **Render Docker Web Service for Spring Boot**. `VITE_API_BASE_URL` points to the Render origin; Render's `FRONTEND_ORIGIN` must match the frontend origin. Configure persistent Postgres **before deploying the account update**, or accounts and progress will disappear when Render restarts. Vercel deployment is also prepared with `frontend/vercel.json`. See [docs/HOSTING.md](docs/HOSTING.md) for the hosting comparison. Keep provider keys out of Git and browser environment variables.

## Scope

The semester scope is Machine Learning fundamentals. Prepare blind packets with `python dataset/scripts/reviewer_packets.py reviewer-packets`. Finish independent annotation and adjudication before freezing gold. The model and pilot protocols are in [docs/EXPERIMENT_PROTOCOL.md](docs/EXPERIMENT_PROTOCOL.md) and [docs/PILOT_PROTOCOL.md](docs/PILOT_PROTOCOL.md).

## Reproduce the evaluations

Run the deterministic selection simulation from `backend/` with
`mvn "-Dtest=SelectionSimulationTest" test`. It uses the live catalog and selector with
150 synthetic learner profiles, one known gap per profile, and a 12-question budget. Fixed
order uses ascending difficulty and question ID. Random order shuffles the same bank using
seed `20261125 + trial`. A missed gap counts as 13 questions. Mastery MAE includes
unassessed skills at their initial estimate of 0.5.

From `backend/`, run `mvn "-DselectionBenchmark=true" verify` for the extended benchmark and CSV export. See [verification](docs/VERIFICATION_REPORT.md) for the measured trade-off and the conditions that produced it.

For grader evaluation, first complete the gold labels for the selected split and configure
the backend model environment variables above. From `backend/`, run:

```powershell
$env:GRADER_EVAL_SPLIT = 'dev'
mvn "-Dtest=GraderEvaluationTest" test
Remove-Item Env:GRADER_EVAL_SPLIT
```

The runner writes one outcome per case to a new `target/grader-*.jsonl` file. Use
`test_seen` and `test_unseen` once the model configurations are fixed. From the repo root,
run `python dataset/scripts/score_grader.py backend/target/<run-file>.jsonl` for grading
accuracy, label precision/recall/F1, validation failures, and median latency.
