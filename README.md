# Adaptive Learning

A semester project exploring whether GenAI can assess Machine Learning fundamentals, detect misconceptions, and adapt questions and teaching. The planned loop is **assess → estimate skills → identify gaps → teach → reassess → update**.

This is an initial scaffold. The API exposes `GET /api/health`; the UI displays its status. The remaining modules are planned in [docs/TASKS.md](docs/TASKS.md), with the generative model design in [docs/MODEL_ARCHITECTURE.md](docs/MODEL_ARCHITECTURE.md). The original proposal is [docs/project-plan.docx](docs/project-plan.docx).

## Structure

```text
backend/        Spring Boot API, Maven build, Dockerfile, and JUnit tests
frontend/       React + TypeScript + Vite interface
data/           Versioned ML skill graph and question bank
docs/           Architecture, hosting plan, tasks, and original proposal
```

## Run locally

Requires Java 17+, Maven 3.6.3+, Node 20.19+ (or 22.12+), and npm.

```powershell
cd backend
mvn spring-boot:run
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to Spring Boot on port 8080. Run `mvn test` from `backend/`, and `npm run lint` plus `npm run build` from `frontend/`.

## Deployment

The proposed free setup is **Cloudflare Pages for the static frontend** and **Render Docker Web Service for the Spring Boot API**. See [docs/HOSTING.md](docs/HOSTING.md) for configuration and free-tier limits. Neither service has been deployed yet. Do not commit provider keys or identifiable learner responses.

## Scope

Start with 10–15 ML skills, a reviewed question bank, free-form answer evaluation, a simple learner model, adaptive question selection, personalized teaching, and reassessment. Compare the adaptive approach with random and fixed question sequences. Automatic question generation and advanced tracing are stretch goals.
