# Adaptive Learning

A semester project exploring whether GenAI can assess Machine Learning fundamentals, detect misconceptions, and adapt questions and teaching. The planned loop is **assess → estimate skills → identify gaps → teach → reassess → update**.

The current pilot has eight starter questions across four skills, adaptive question selection, student accounts with saved progress, and a configurable generative-model gateway for answer evaluation and hints. The dashboard shows the current catalog, assessment, radar skill map, and insights. Teacher and reviewer accounts see aggregate results; admins assign roles. Karishma's 15-skill graph, 33 questions, and 39 misconception labels remain in `*.proposed.json` pending review; they do not affect the live assessment. The fine-tuned model has not been trained yet. See [docs/MODEL_REQUIREMENTS.md](docs/MODEL_REQUIREMENTS.md).

## Structure

```text
backend/                          Spring Boot API, catalog, assessment logic, tests
backend/src/main/resources/data/  Skill graph and pilot question bank
frontend/                         React + TypeScript + Vite interface, account views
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

Expand to 10–15 reviewed ML skills, collect human-labeled training/evaluation data, fine-tune the Qwen3 LoRA adapter, and compare it with a prompted API baseline. Evaluate the adaptive approach against random and fixed question sequences.
