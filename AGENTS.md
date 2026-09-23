# Repository Guidelines

## Project Structure

`backend/` contains the Spring Boot Maven API and JUnit tests. `frontend/` contains the React/TypeScript Vite app. `data/` holds the skill graph and question bank. `docs/` holds the plan, architecture, hosting notes, and task split. Keep assessment, LLM evaluation, learner modeling, selection, and teaching in separate backend services as they are implemented.

## Development Commands

From `backend/`, use `mvn spring-boot:run` to start the API and `mvn test` to run tests. From `frontend/`, use `npm install`, `npm run dev`, `npm run lint`, and `npm run build`. The Vite dev server proxies `/api` to port 8080.

## Style and Testing

Use four-space indentation and `PascalCase` classes in Java. Use two-space indentation, TypeScript types, `PascalCase` React components, and `camelCase` variables in the frontend. Keep stable IDs such as `q_supervised_001`. Name Java tests `*Test.java`; add tests for state updates, selection rules, and malformed GenAI responses. Avoid network calls in unit tests.

## Commits and Pull Requests

Use short, imperative commit subjects. In pull requests, describe affected behavior and modules, link the relevant task or plan section, report test results, and include screenshots when the UI changes.

## Security and Scope

Keep provider keys in host environment settings; never commit them or identifiable learner responses. Prioritize the working ML fundamentals loop: assess, estimate, teach, reassess, update. Advanced tracing and automatic question generation are stretch goals. See `docs/HOSTING.md` before deploying.
