# Adaptive Learning

A semester project exploring whether GenAI can assess Machine Learning fundamentals, detect misconceptions, and adapt questions and teaching. The planned loop is **assess → estimate skills → identify gaps → teach → reassess → update**.

The current pilot has eight starter questions across four skills, adaptive question selection, a learner profile, and a configurable generative-model gateway for answer evaluation and hints. The dashboard shows the current catalog, assessment, radar skill map, and insights, and resumes the browser's last assessment. Karishma's 15-skill graph, 33 questions, and 39 misconception labels remain in `*.proposed.json` pending review; they do not affect the live assessment. The fine-tuned model has not been trained yet. See [docs/MODEL_REQUIREMENTS.md](docs/MODEL_REQUIREMENTS.md).

## Structure

```text
backend/                          Spring Boot API, catalog, assessment logic, tests
backend/src/main/resources/data/  Skill graph and pilot question bank
frontend/                         React + TypeScript + Vite interface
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

For a local endpoint without a key, leave `MODEL_API_KEY` unset. The gateway requests JSON and validates scores and skill IDs before learner state changes. It returns an error if the model is unavailable or produces malformed output; it never silently substitutes simulated grading. The API contract is `POST /api/assessment/start` followed by `POST /api/assessment/answer`. The browser currently holds assessment state between requests; there is no account system or durable storage.

## Deployment

The current setup is **Cloudflare Workers static assets for the frontend** and **Render Docker Web Service for Spring Boot**. `VITE_API_BASE_URL` points to the Render origin; Render's `FRONTEND_ORIGIN` must match the frontend origin. Vercel deployment is also prepared with `frontend/vercel.json`. See [docs/HOSTING.md](docs/HOSTING.md) for the hosting comparison. Keep provider keys out of Git and browser environment variables.

## Scope

Expand to 10–15 reviewed ML skills, collect human-labeled training/evaluation data, fine-tune the Qwen3 LoRA adapter, and compare it with a prompted API baseline. Evaluate the adaptive approach against random and fixed question sequences.
