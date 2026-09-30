# Hosting Recommendation

## Use these hosts

- **Frontend: Cloudflare Pages.** The React/Vite build is static, and purely static Pages requests are free and unlimited. Set the project root to `frontend`, build command to `npm run build`, output directory to `dist`, and `VITE_API_BASE_URL` to the public API origin.
- **Spring Boot API: Render Free Web Service.** Use the GitHub repo, Docker runtime, root directory `backend`, and health check path `/api/health`. Set `FRONTEND_ORIGIN` to the exact Cloudflare Pages origin, without a trailing slash. Render provides `PORT`; the app reads it.
- **Generative model: separate provider or inference host.** Set `MODEL_API_URL` to an OpenAI-compatible chat-completions URL, `MODEL_NAME`, and a server-side `MODEL_API_KEY` if needed. Use a hosted API for the baseline. The fine-tuned Qwen3 adapter needs its own measured inference hardware; do not put weights inside the 512 MB Render API service.

This is a recommendation, not a deployment. No account, domain, or model endpoint has been configured.

## Limits that matter

Cloudflare Pages static assets do not use the Workers daily request quota; Pages Functions and Workers Free share a 100,000-request/day limit. Render Free provides 750 instance hours per workspace per month and sleeps after 15 idle minutes; waking can take about a minute. Its filesystem is ephemeral. The pilot sends state back to the browser, but real learner history needs a durable external database. Render's free Postgres expires after 30 days.

For a fully self-hosted free experiment, Oracle Cloud Always Free Ampere A1 currently offers an Arm VM allowance equivalent to 2 OCPUs and 12 GB RAM. It is a possible host for Spring Boot plus a quantized model, but CPU inference latency and Arm compatibility must be benchmarked first. Capacity in the account home region can be unavailable, and setup requires VM administration. Railway can run the Java container but its Free plan includes only $1/month in resource credit. Hugging Face Docker Spaces can run a custom server, but creating a new Docker Space currently requires a paid account even though CPU Basic has no hourly hardware charge. Vercel is also suitable for this static frontend; its serverless functions are not the intended host for this long-running Spring Boot server.

The API request limit is unlikely to be the first constraint for a class demo. Model-provider quotas, inference latency, Render cold starts, and persistent storage matter more. Recheck terms before deployment.

Sources: [Cloudflare Pages static requests](https://developers.cloudflare.com/pages/functions/routing/), [Workers limits](https://developers.cloudflare.com/workers/platform/limits/), [Render free plan](https://render.com/docs/free), [Render Docker deploys](https://render.com/docs/docker), [Railway pricing](https://docs.railway.com/pricing/plans), [Hugging Face Spaces](https://huggingface.co/docs/hub/spaces-overview), [Vercel Hobby](https://vercel.com/docs/plans/hobby), [Oracle Always Free compute](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm).
