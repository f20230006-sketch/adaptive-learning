# Deployment controls and rollback

Verified on 3 December 2026. Render hosts the Spring Boot API. The published frontend uses a `workers.dev` hostname and the repository describes a Cloudflare Worker serving static assets. The GitHub tree has a backend Dockerfile. It has no GitHub Actions deployment workflow, Render Blueprint, or Worker configuration file. This does not reveal provider-side Git settings. The linked branches, deployment switches, preview switches, and current live revisions require confirmation in the hosting dashboards. Treat a merge into `main` as capable of deploying until these are confirmed.

## Before approving a merge

| Service | Settings to inspect | Behavior to expect |
|---|---|---|
| Render | Web Service → Settings → connected repository and branch, Auto-Deploy, build filters, Pull Request Previews | With `main` linked, On Commit deploys a merge. After CI Checks Pass deploys only when Render detects passing checks. Off leaves deployment manual. A PR can create its own preview if automatic previews are enabled. |
| Cloudflare | Workers & Pages → Worker → Settings → Build or Builds → connected repository, Branch control, production branch, preview builds, watch paths and deploy command | A push to the configured production branch runs its build and deploy command if Workers Builds is active. Non-production pushes can create previews. If the Worker has no connected Git build or other deployment automation, a Git merge alone cannot deploy it. |

For a merge-only release, set Render Auto-Deploy to Off. On Cloudflare, use the existing dashboard build and integration controls to pause the production build trigger. If the account only exposes a disconnect control, capture the current configuration and ask the service owner to approve any disconnect separately. Check preview modes as well. Keep previews on nonproduction resources and exclude the integration branch from preview triggers if review must remain code-only. Record the live Render deployment ID and commit SHA, the live Worker version ID, and the current nonsecret configuration in the release record. These are instructions for an authorized release operator.

## Proposed settings for an authorized release

- Render uses the Docker runtime, root and Docker build context `backend`, Dockerfile `./Dockerfile` relative to that root, and health path `/api/health`. Keep the exact browser origin in `FRONTEND_ORIGIN`. Retain the existing persistent PostgreSQL service and set its JDBC URL, user and password in Render. Render provides the application port. Keep model settings and any key on the backend. Record whether hosted grading is using the `original` prompt and an approved hosted model. Do not point a hosted service at a classroom laptop's loopback API. Keep `MASTERY_UPDATE_POLICY=mean` and use `TEACHING_POLICY=process` when the safe classroom profile is desired. Use `CATALOG_VERSION=expanded-v1` only after checking the live catalogue and existing sessions.
- Workers serves Vite's `dist` assets with SPA navigation support. Build from `frontend` with the committed lockfile, `npm ci` and `npm run build`. Set `VITE_API_BASE_URL` to `https://adaptive-learning-m8ah.onrender.com` during the frontend build. Keep asset paths and SPA fallback aligned with the active Worker settings. Check the browser request origin and CORS before switching traffic.
- For a deliberate rollout, use the approved merge SHA and preserve compatible backend and frontend versions. Verify backend health, a login with a designated synthetic learner, current assessment, the intended catalogue, one assessment only when authorized for the configured model, and history after signing in again. Then verify the frontend and API together.

## Rollback

1. Pause the affected service's automatic deployment trigger so the failed build cannot immediately return. Record the failed revision and current database state.
2. In Render, open the service's **Deploys**, locate the last successful known-good deployment, and select **Rollback**. Dashboard rollback disables auto-deploys. If the artifact has expired, deploy the recorded known-good commit using **Manual Deploy → Deploy a specific commit**. Verify health and the synthetic session.
3. In Cloudflare, open the Worker's **Deployments**, locate the recorded known-good version, and select **Rollback**. If the version has expired, rebuild the known-good Git SHA with its recorded build settings. Check the public URL in a fresh browser session, including static asset loading and authenticated API calls.
4. Application rollback leaves durable records in place. Keep database restores separate and authorized. If expanded catalogue sessions already exist, retain a backend that can read their question IDs. Validate persistent session history and record the live backend SHA and Worker version before re-enabling automation.

Sources [Render deploy configuration](https://render.com/docs/deploys), [Render rollback](https://render.com/docs/rollbacks), [Cloudflare Workers branch controls](https://developers.cloudflare.com/workers/ci-cd/builds/build-branches/), [Cloudflare Workers rollback](https://developers.cloudflare.com/workers/versions-and-deployments/rollbacks/).
