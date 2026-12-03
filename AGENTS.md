# Repository Guidelines

## Project Structure

`backend/` contains the Spring Boot API, JUnit tests, and `src/main/resources/data/` skill graph and question bank. `frontend/` contains the React/TypeScript Vite app. `docs/` holds the architecture, model plan, hosting notes, and task split. Keep assessment, LLM evaluation, learner modeling, selection, and teaching as separate backend components.

## Development Commands

From `backend/`, use `mvn spring-boot:run` to start the API and `mvn test` to run tests. From `frontend/`, use `npm ci`, `npm run dev`, `npm run lint`, and `npm run build`. The Vite dev server proxies `/api` to port 8080. Grading requires `MODEL_API_URL` and `MODEL_NAME`; keep `MODEL_API_KEY` in environment settings.

## Style and Testing

Use four-space indentation and `PascalCase` classes in Java. Use two-space indentation, TypeScript types, `PascalCase` React components, and `camelCase` variables in the frontend. Keep stable IDs such as `q_supervised_001`. Name Java tests `*Test.java`; add tests for state updates, selection rules, invalid model output, and HTTP contracts. Avoid external model calls in unit tests.

## Commits and Pull Requests

Use short, imperative commit subjects. In pull requests, describe affected behavior and modules, link the relevant task or plan section, report test results, and include screenshots when the UI changes.

## Security and Scope

Keep provider keys in host environment settings; never commit them or identifiable learner responses. The current question bank is a pilot, and browser-held learner state is not durable or tamper-proof. Prioritize the ML fundamentals assess → estimate → teach → reassess loop. Advanced tracing and automatic question generation are stretch goals.
