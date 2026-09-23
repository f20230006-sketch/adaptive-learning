# Free Hosting Plan

## Recommended setup

Deploy the static React/Vite frontend to **Cloudflare Pages** and the Spring Boot API to a **Render Free Web Service** using `backend/Dockerfile`. This keeps the Java server intact while giving the static site generous request capacity. The API and frontend are not deployed yet.

### Cloudflare Pages

Connect the GitHub repo. Set **root directory** to `frontend`, **build command** to `npm run build`, and **output directory** to `dist`. Add `VITE_API_BASE_URL=https://<your-render-service>.onrender.com` in the Pages build settings. Purely static Pages requests are unlimited on the free plan; the free plan allows 500 builds per month. Adding Pages Functions would use Workers quotas.

### Render API

Create a Web Service from the same GitHub repo. Choose **Docker**, set **root directory** to `backend`, use the Free instance, and set health check path to `/api/health`. Set `FRONTEND_ORIGIN` to the exact Cloudflare Pages origin (no trailing slash). Spring Boot reads Render's `PORT` environment variable. Keep LLM keys in Render environment settings when integration is added.

Render's free service receives 750 instance hours per workspace each month and spins down after 15 idle minutes; wake-up can take about a minute. Its filesystem is ephemeral. Do not store learner state or a database file locally on the service. Render's free Postgres database expires after 30 days, so choose a separately persistent database before collecting real learner history.

## Alternatives

- **Vercel:** good for a static Vite frontend. Its Hobby plan includes 1 million function invocations, but its functions are a different runtime model from this long-running Spring Boot API.
- **Cloudflare Workers:** 100,000 requests/day on the free plan, but Workers do not run this Spring Boot JVM server directly. Use them only for a separate edge API or proxy.
- **Railway:** can run the Java container, but the Free plan provides only $1/month in resource credit. Estimate actual JVM memory and uptime before relying on it for a semester demo.
- **Hugging Face Spaces:** Docker Spaces can run a custom Spring Boot container, and CPU Basic has 2 vCPUs and 16 GB RAM. However, creating a new Docker Space currently requires a paid PRO/Team/Enterprise plan even when CPU Basic has no hourly cost. Static Spaces remain free, but Cloudflare Pages is a simpler static frontend host.

There is no single meaningful request limit for the whole system: LLM provider quotas, backend CPU/memory, cold starts, and database limits also matter. Recheck each provider's current terms before deploying.

Sources: [Cloudflare Pages static requests](https://developers.cloudflare.com/pages/functions/routing/), [Cloudflare Pages limits](https://developers.cloudflare.com/pages/platform/limits/), [Workers limits](https://developers.cloudflare.com/workers/platform/limits/), [Render free plan](https://render.com/docs/free), [Render Docker deploys](https://render.com/docs/docker), [Railway pricing](https://docs.railway.com/pricing/plans), [Vercel Hobby](https://vercel.com/docs/plans/hobby), [Hugging Face Spaces overview](https://huggingface.co/docs/hub/spaces-overview), [Docker Spaces](https://huggingface.co/docs/hub/spaces-sdks-docker).


