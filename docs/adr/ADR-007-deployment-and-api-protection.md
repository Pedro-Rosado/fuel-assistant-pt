# ADR-007: Deployment, API protection and observability

- Status: proposed
- Date: 2026-12-10

## Context
Until now the assistant only runs on the developer's laptop (`python -m agent.ask`).
A portfolio project must be usable from a link: a recruiter opens a page, asks a
question about fuel prices and gets an answer with a map, without installing anything.

Constraints:
- **Zero cost, and no way to be charged.** No credit card is registered anywhere: a
  service that runs out of free usage must stop, not bill.
- **The model quotas are small** (ADR-003): Groq counts requests per model per day
  (announced to drop to 100 per model from 14 December 2026), OpenRouter allows about
  50 free requests per day for the whole account. A public link can exhaust them in
  minutes, so the API must protect them.
- **Hosting options changed in 2026:**
  - Hugging Face Spaces, the first choice, now requires a paid plan for any Space
    that runs code (Docker or Gradio); only static Spaces remain free;
  - Google Cloud Run wakes in seconds and has a monthly free tier, but needs a billing
    account with a card. Its spend caps can pause the service, but a card would be on file;
  - Render Free needs no card in principle (it sometimes asks one for verification),
    has 512 MB and 0.1 CPU, and sleeps after 15 idle minutes (about one minute to wake);
  - Vercel Hobby runs Python (FastAPI) as serverless functions, with no card: usage
    beyond the free allowance pauses the account until the next 30-day period, and is
    never billed.
- **The answer cannot be streamed.** Every answer is validated before it is shown
  (ADR-004), so the API returns whole answers.
- **The database** is the Neon `production` branch (ADR-001); it scales to zero.
- Observability was moved here from ADR-003 and ADR-004.

## Options considered
1. Backend hosting: Hugging Face Spaces (now paid) / Google Cloud Run (card) /
   Render Free / Vercel Hobby.
2. Frontend: served by the API / a separate static page on GitHub Pages.
3. Quota protection: none / per-IP limit and a global daily cap / plus a captcha /
   an access key.
4. When the daily cap is reached: answer from the cache only / degrade to a smaller
   model / refuse everything.
5. Observability: logs only / Langfuse Cloud (free Hobby plan) / self-hosted Langfuse.

## Decision
1. **Backend: Vercel Hobby**, the FastAPI app as one Python function:
   - **no card on the account**: if the monthly allowance (4 hours of active CPU,
     360 GB-hours of memory, 1 million invocations) is exceeded, Vercel pauses the
     project; nothing can be billed. Active CPU excludes time spent waiting on the
     network, and the assistant mostly waits (models, DGEG, Neon): the expected use
     is a small fraction of the allowance;
   - deployed by Vercel's Git integration: a push to `main` deploys production;
     preview deployments (other branches) stay behind Vercel's deployment protection
     and use the Neon `dev` branch;
   - the function region set to the one nearest to the Neon region (database
     latency is paid on every tool call); maximum duration 60 s;
   - secrets (database URL, Groq, OpenRouter, ORS, Langfuse, IP-hash salt) in Vercel's
     environment variables, scoped to Production or Preview; never in the repository;
   - **serverless consequences**, accepted:
     - every request may start a new instance: the database connection is opened
       per request (Neon's pooled endpoint), and in-memory caches (live prices) only
       help within one instance. Conversation memory and the answer cache already
       live in Neon, so nothing that matters is lost;
     - nothing runs after the response: traces are flushed before returning;
   - the runtime dependencies (`requirements.txt`) contain only what the API needs;
     ingestion, tests and evaluations move to `requirements-dev.txt`, so the function
     stays well under the 500 MB Python bundle limit.
2. **Frontend: a static page on GitHub Pages** (`web/` in this repository, published
   by GitHub Actions), linked from the portfolio site:
   - plain HTML and JavaScript, no build step: a chat, buttons for clarification
     options, "use my location", and a map of the stations of the answer;
   - map: Leaflet with OpenStreetMap tiles and their attribution (light use, within
     the OSM tile policy);
   - the page opens at once even while the backend wakes up ("a acordar o assistente…");
   - the conversation id is a random UUID kept in the browser (ADR-003 memory).
3. **API** (FastAPI):
   - `POST /chat` `{message, conversation_id, location?}` ->
     `{type, text, options, sources, stations}`; `stations` are the stations the
     answer cites, with coordinates, for the map;
   - `GET /health`;
   - CORS only for the GitHub Pages origin (and localhost in development);
   - messages longer than 500 characters are refused; `/docs` is disabled in production.
4. **Quota protection: a per-IP limit and a global daily cap**, counted in Neon
   (table `usage`), so the counts are shared by every serverless instance:
   - defaults: **10 questions per IP per day** and **80 questions per day** in total.
     Rough arithmetic: a question costs 2 to 3 model calls, and the free quotas give
     a few hundred calls per day across Groq's models and OpenRouter. Both numbers are
     settings, raised when OpenRouter credits are bought;
   - **answers from the cache do not count** (they cost no model call, ADR-003);
   - the IP is stored **only as a salted hash**, and the counters are deleted by the
     daily ingestion job (like idle conversations);
   - the client IP is read from the header set by Vercel's edge (`x-forwarded-for`).
5. **When a limit is reached, the cache still answers.** A question already in the
   answer cache gets its answer; any other gets a clear message ("Atingiste o limite
   de perguntas de hoje" or "O assistente atingiu o limite diário; volta amanhã"),
   with HTTP 429. No smaller model: a worse answer is worse than no answer.
6. **Observability: Langfuse Cloud, Hobby plan** (free: 50k units per month, 30 days
   of data, 2 users; no card):
   - one trace per question: model calls, tool calls, validator rejections, rung,
     model that answered, tokens (including cached), cache hit, response type;
   - switched on by environment variables: without the keys, nothing is sent
     (tests, evaluations and development stay offline);
   - **no personal data**: no IP, and no shared coordinates (they never reach the
     model either, ADR-003);
   - the evaluation report (ADR-006) remains the measurement of quality; Langfuse is
     for what real users do.
7. **Alerts:** Vercel's e-mails when the usage approaches the Hobby allowance, and
   GitHub's e-mail when the daily ingestion fails. The daily cap being reached is
   logged and visible in Langfuse; no alert until there is real traffic.

## Consequences
- **Easier:**
  - The assistant is one link away, and the page loads instantly.
  - It cannot cost money: no card is registered with any provider.
  - Deployment is a `git push`; no container, registry or cloud account to manage.
  - The free model quotas cannot be drained by one visitor or a bot.
  - Every production answer can be inspected in Langfuse, with the model and the
    validator's verdicts.
- **Harder:**
  - Two deploys: the API (Vercel) and the page (GitHub Pages), with CORS between them.
  - Serverless: a new connection to Neon per request, and cold starts of a few
    seconds (Vercel and Neon both scale to zero).
  - Vercel Hobby is for personal, non-commercial use: fine for a portfolio, not for a
    product.
  - If the allowance is exhausted (an attack), the assistant is down until the next
    period; and a popular day ends with "volta amanhã" until credits are bought.
- **Monitor:** questions per day and cap hits, share answered from the cache,
  latency, rung-2 and fallback rates, 429s per provider (Langfuse); Vercel usage
  against the Hobby allowance.
- **Revisit if:**
  - the daily cap is hit on most days (buy OpenRouter credits, raise the caps);
  - bots get past the per-IP limit (add a captcha, e.g. Cloudflare Turnstile);
  - Vercel's Hobby allowance or terms change, or the project becomes commercial;
  - Langfuse units approach 50k per month.