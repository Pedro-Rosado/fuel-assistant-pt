# fuel-assistant-pt

An AI assistant for fuel prices in mainland Portugal. Ask in plain Portuguese where the
cheapest fuel is near a place or along a route, whether a cheaper station is worth the
drive, or whether a station is open now. Answers come from official DGEG data, and every
price, distance and time in an answer is checked against the tool results before the
user sees it.

**Live demo:** https://pedro-rosado.github.io/fuel-assistant-pt/ · **API:** https://fuel-assistant-pt.vercel.app/health

> "Gasóleo mais barato perto do NorteShopping"
> "Gasolina 95 de Coimbra para Lisboa"
> "Compensa ir a Santo Tirso atestar 50 litros?"
> "A BP da Circunvalação está aberta?"

## What makes it different

- **Grounded answers, not trusted ones.** The model never writes a price. It writes tags
  such as `{price:1234:2101}`, and the server renders them from the tool results.
  A validator rejects any answer that cites a station, price or distance the tools did
  not return. After two rejections the question moves to a larger model, and if that
  also fails, a deterministic answer is built from the tool results (ADR-004).
- **Free models with a fallback ladder.** Each question starts on a medium open model. A
  rung is a chain of providers (Groq, OpenRouter): a quota error or a timeout moves the
  same request to the next provider. Models are changed in `agent/models.yaml`, never in
  code (ADR-003).
- **Few, coarse tools.** Four tools that each do a whole job: find the cheapest stations
  nearby, find the cheapest stations on a route (with detour), check whether a cheaper
  station is worth the drive, and get one station's details. Location is resolved inside
  the tools, against a gazetteer and the station data (ADR-002).
- **Measured, not assumed.** An evaluation suite of 30 questions with deterministic checks
  and an LLM judge. Judge scores only count for a criterion once they agree with blind
  human labels (Cohen's kappa ≥ 0.8 on at least 30 labels) (ADR-006).
- **Zero hosting cost.** The API runs on Vercel Hobby, the page on GitHub Pages, the data
  on Neon Postgres, the raw layer on Hugging Face and traces on Langfuse Cloud. None of
  them needs a payment card. A per-IP limit and a global daily cap protect the free
  quotas; when the cap is reached, only cached answers are served (ADR-007).

## Architecture

```mermaid
flowchart LR
    subgraph Daily["Daily, 09:17 UTC (GitHub Actions)"]
        DGEG[(DGEG API)] --> ING[ingestion.run]
        ING --> HF[(Hugging Face<br/>raw payloads)]
    end
    ING --> PG[(Neon Postgres + PostGIS<br/>stations SCD2, change-only prices)]

    U[Browser<br/>GitHub Pages + Leaflet] -->|POST /chat| API[FastAPI on Vercel]
    API --> LIM{limits<br/>per IP / global}
    LIM --> CACHE{answer cache}
    CACHE -->|miss| AG[LangChain agent<br/>model ladder]
    AG --> TOOLS[4 tools]
    TOOLS --> PG
    TOOLS --> LIVE[(DGEG live prices)]
    TOOLS --> ORS[(openrouteservice<br/>routes)]
    AG --> VAL[validator + renderer]
    VAL --> API
    API -.-> LF[(Langfuse traces)]
```

## Repository layout

| Path | What it holds |
|---|---|
| `ingestion/` | Daily collection: DGEG client, quality gate, SCD2 load, raw layer upload |
| `db/` | Idempotent SQL: schema, places gazetteer, conversation memory, answer cache, usage |
| `agent/` | The assistant: tools, prompts, model ladder (`models.yaml`), conversation memory, answer cache |
| `agent/answer/` | Evidence from tool results, tag validator, renderer, deterministic fallback, map points |
| `server/` | FastAPI app: `/chat`, `/health`, limits, request schemas, Langfuse tracing |
| `web/` | The chat page with the map (static, published to GitHub Pages) |
| `evals/` | Evaluation questions, checks, LLM judge, labelling and calibration CLIs, reports |
| `docs/adr/` | Architecture Decision Records |
| `tests/` | Unit tests (pytest) |
| `app.py`, `vercel.json`, `.python-version` | Vercel entrypoint and settings |

## Decisions (ADRs)

| ADR | Decision | Status |
|---|---|---|
| [001](docs/adr/ADR-001-data-collection-and-storage.md) | Collection and storage of DGEG fuel price data | accepted |
| [002](docs/adr/ADR-002-location-distance-and-live-prices.md) | Location resolution, distance, "is it worth the detour?", live prices | accepted |
| [003](docs/adr/ADR-003-models-and-router.md) | Models and router: ladder of open models, provider fallback chain | accepted |
| [004](docs/adr/ADR-004-answer-format-and-grounding-validator.md) | Answer format (tags rendered from tool results) and grounding validator | accepted |
| 005 | ERSE document retrieval (hybrid search, reranking, citations) | to write |
| [006](docs/adr/ADR-006-evaluation-strategy.md) | Evaluation: deterministic checks, calibrated LLM judge, repetitions | accepted |
| [007](docs/adr/ADR-007-deployment-and-api-protection.md) | Deployment (Vercel + GitHub Pages), API protection, observability | accepted |
| 008 | MCP server exposing the assistant's tools | to write |

## Run it locally

Requirements: Python 3.14, a Postgres database with PostGIS (a free Neon branch works),
and free API keys for Groq, OpenRouter and openrouteservice.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# Create the tables (every file is idempotent)
psql "$DATABASE_URL" -f db/schema.sql
for f in db/0*.sql; do psql "$DATABASE_URL" -f "$f"; done

# Load today's data
python -m ingestion.run
```

Create a `.env` file in the project root (it is gitignored; never commit it):

| Variable | Needed for | Notes |
|---|---|---|
| `DATABASE_URL` | everything | `postgresql://…` connection string |
| `GROQ_API_KEY` | the assistant | free tier |
| `OPENROUTER_API_KEY` | the assistant | free models only |
| `ORS_API_KEY` | routes | openrouteservice, free tier |
| `MODEL_PROFILE` | optional | `production` (default) or `local` (Ollama) |
| `HF_REPO_ID`, `HF_TOKEN` | ingestion | raw layer upload; skipped if unset |
| `CORS_ORIGINS` | server | comma-separated origins allowed to call the API |
| `IP_HASH_SALT` | server | required in production; random secret for hashing IPs |
| `LANGFUSE_TRACING`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | optional | tracing is off unless all three are set |

Then ask:

```bash
python -m agent.check_models                                   # which models answer today
python -m agent.ask "gasóleo mais barato perto do NorteShopping"
python -m agent.ask --chat                                     # a conversation, with memory
```

Or run the API and the page:

```bash
uvicorn server.main:app --reload                 # http://localhost:8000/docs
python -m http.server 8080 -d web                # in a second terminal
# open http://localhost:8080/?api=http://localhost:8000
# (add http://localhost:8080 to CORS_ORIGINS)
```

## Tests and evaluations

```bash
python -m pytest -q                              # unit tests

python -m evals.run --pause 15                   # live suite: 30 questions, free quotas (15-25 min)
python -m evals.run --repeat 3 --baseline "…"    # a baseline, each question 3 times
python -m evals.label <run_id>                   # blind human labels for judge calibration
python -m evals.calibrate                        # agreement between judge and labels
```

The live suite runs manually, not in CI: it uses free quotas and its results vary with
the providers' load.

## API

`POST /chat`

```json
{"message": "gasóleo mais barato em Matosinhos",
 "conversation_id": "a-uuid-from-the-client",
 "location": {"lat": 41.18, "lon": -8.69}}
```

Returns `{type, text, options, stations, question, cached}`: `type` is `answer`,
`clarification` or `unavailable`; `options` are the buttons for a clarification;
`stations` are the cited stations with coordinates and price for the map. When a limit is
reached the API returns `429` with a message for the user.

## Data and credits

- Fuel prices and stations: [DGEG, Direção-Geral de Energia e Geologia](https://precoscombustiveis.dgeg.gov.pt/).
  Prices are published by the stations themselves; the assistant shows when each price
  was last updated.
- Routes: [openrouteservice](https://openrouteservice.org/).
- Maps: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, via [Leaflet](https://leafletjs.com/).

This is a personal portfolio project, not affiliated with DGEG or any fuel company.