
https://github.com/user-attachments/assets/26aa7f1f-59f3-43b0-9592-39fcabd76517

<sub>Music: "Werq" by Kevin MacLeod (incompetech.com), licensed under
[Creative Commons: By Attribution 4.0](https://creativecommons.org/licenses/by/4.0/).</sub>


# fuel-assistant-pt

An AI assistant for fuel prices in mainland Portugal. Ask in plain Portuguese where the
cheapest fuel is near a place or along a route, whether a cheaper station is worth the
drive, whether a station is open now, or how much of the price is tax. Prices come from
official DGEG data, explanations from ERSE documents, and every price, distance, time and
cited number in an answer is checked against the tool results before the user sees it.

**Live demo:** https://pedro-rosado.github.io/fuel-assistant-pt/ · **API:** https://fuel-assistant-pt.vercel.app/health ·
**MCP server:** `https://fuel-assistant-pt.vercel.app/mcp` (see [Use it from your AI client](#use-it-from-your-ai-client))

**Status:** complete (December 2026). Final evaluation: 37 of 39 questions pass (95%).

> "Gasóleo mais barato perto do NorteShopping"
> "Gasolina 95 de Coimbra para Lisboa"
> "Compensa ir a Santo Tirso atestar 50 litros?"
> "A BP da Circunvalação está aberta?"
> "Quanto do preço do gasóleo são impostos?"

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
- **Cited answers about taxes and price formation (RAG).** Questions such as "o que é o
  ISP?" are answered only from ERSE documents: the ERSExplica explainer and the latest
  weekly price-supervision report, loaded every Monday. Search is hybrid: Postgres
  full-text with an IDF ranking, plus `gemini-embedding-001` vectors in pgvector, fused
  with Reciprocal Rank Fusion; if the embedding call fails, full-text answers alone. The
  model cites a passage with `{doc:ID}`, and **every number in that sentence must be
  printed in the cited passage**: a computed or remembered figure is rejected. Sources
  are listed with their date, and an out-of-date weekly report is flagged (ADR-005).
- **Few, coarse tools.** Five tools that each do a whole job: find the cheapest stations
  nearby, find the cheapest stations on a route (with detour), check whether a cheaper
  station is worth the drive, get one station's details, and search the ERSE documents.
  Location is resolved inside the tools, against a gazetteer and the station data (ADR-002).
  The same five tools are also an **MCP server**, so Claude, Cursor or VS Code can use
  them directly, with structured results and the sources attached (ADR-008).
- **Measured, not assumed.** An evaluation suite of 39 questions, run up to 3 times each, with
  deterministic checks (type, tools, arguments, tags, cited document) and an LLM judge.
  The final baseline (2026-12-13, `evals/baselines/`): **37 of 39 questions pass (95%)**,
  88% of turns valid at the first try, no fallback answers, no regressions against the
  previous baseline.
  The judge was calibrated against 36 human-reviewed labels: its agreement stayed below
  the 0.8 threshold on all four criteria (Cohen's kappa 0.00 to 0.75), so for now it is
  reported for information and only the deterministic checks decide pass or fail. A
  criterion starts to count once its kappa reaches 0.8 (ADR-006). The cases the judge
  missed became deterministic rules instead (validator rule 7, ADR-004).
- **Zero hosting cost.** The API runs on Vercel Hobby, the page on GitHub Pages, the data
  on Neon Postgres (PostGIS and pgvector), the raw layer on Hugging Face, embeddings on
  the Gemini free tier, map tiles from OpenFreeMap and traces on Langfuse Cloud. None of
  them needs a payment card. A per-IP limit and a global daily cap protect the free
  quotas; when the cap is reached, only cached answers are served (ADR-007).

## Architecture

```mermaid
flowchart LR
    subgraph Daily["Daily, 09:17 UTC (GitHub Actions)"]
        DGEG[(DGEG API)] --> ING[ingestion.run]
        ING --> HF[(Hugging Face<br/>raw payloads)]
    end
    subgraph Weekly["Mondays (GitHub Actions)"]
        ERSE[(ERSE weekly report PDF)] --> EING[ingestion.erse<br/>extract, chart by vision, embed]
        EING --> HF
    end
    ING --> PG[(Neon Postgres + PostGIS + pgvector<br/>stations SCD2, change-only prices,<br/>ERSE passages)]
    EING --> PG

    U[Browser<br/>GitHub Pages, Leaflet + MapLibre] -->|POST /chat| API[FastAPI on Vercel]
    API --> LIM{limits<br/>per IP / global}
    LIM --> CACHE{answer cache}
    CACHE -->|miss| AG[LangChain agent<br/>model ladder]
    AG --> TOOLS[5 tools]
    TOOLS --> PG
    TOOLS --> GEM[(Gemini<br/>embeddings)]
    TOOLS --> LIVE[(DGEG live prices)]
    TOOLS --> ORS[(openrouteservice<br/>routes)]
    AG --> VAL[validator + renderer]
    VAL --> API
    API -.-> LF[(Langfuse traces)]
```

## Repository layout

| Path | What it holds |
|---|---|
| `ingestion/` | Daily DGEG collection (client, quality gate, SCD2 load, raw layer upload) and the weekly ERSE load (PDF extraction, chart read by vision, embeddings) |
| `db/` | Idempotent SQL: schema, places gazetteer, conversation memory, answer cache, usage, ERSE passages |
| `data/erse/` | Hand-made transcriptions of ERSE content the PDF extraction cannot read |
| `agent/` | The assistant: tools (including the hybrid ERSE search), prompts, model ladder (`models.yaml`), embeddings, conversation memory, answer cache |
| `agent/answer/` | Evidence from tool results, tag and citation validator, presentation rules, renderer, deterministic fallback, map points |
| `server/` | FastAPI app: `/chat`, `/mcp`, `/health`, limits, request schemas, Langfuse tracing |
| `mcp_server/` | The MCP server: the five tools as structured data, over stdio (local) and stateless HTTP (`/mcp`) |
| `web/` | The chat page with the map (one static file, published to GitHub Pages) |
| `evals/` | Evaluation questions, checks, LLM judge, labelling and calibration CLIs, reports |
| `docs/adr/` | Architecture Decision Records |
| `docs/hf-dataset-card.md` | The card of the Hugging Face raw-layer dataset |
| `tests/` | Unit tests (pytest) |
| `app.py`, `vercel.json`, `.python-version` | Vercel entrypoint and settings |

## Decisions (ADRs)

| ADR | Decision | Status |
|---|---|---|
| [001](docs/adr/ADR-001-data-collection-and-storage.md) | Collection and storage of DGEG fuel price data | accepted |
| [002](docs/adr/ADR-002-location-distance-and-live-prices.md) | Location resolution, distance, "is it worth the detour?", live prices | accepted |
| [003](docs/adr/ADR-003-models-and-router.md) | Models and router: ladder of open models, provider fallback chain | accepted |
| [004](docs/adr/ADR-004-answer-format-and-grounding-validator.md) | Answer format (tags rendered from tool results) and grounding validator | accepted |
| [005](docs/adr/ADR-005-erse-document-retrieval.md) | ERSE document retrieval: hybrid search, citations with checked numbers | accepted |
| [006](docs/adr/ADR-006-evaluation-strategy.md) | Evaluation: deterministic checks, calibrated LLM judge, repetitions | accepted |
| [007](docs/adr/ADR-007-deployment-and-api-protection.md) | Deployment (Vercel + GitHub Pages), API protection, observability | accepted |
| [008](docs/adr/ADR-008-mcp-server.md) | MCP server exposing the assistant's tools | accepted |

## Run it locally

Requirements: Python 3.14, a Postgres database with PostGIS and pgvector (a free Neon
branch works), and free API keys for Groq, OpenRouter, openrouteservice and Gemini.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# Create the tables (every file is idempotent)
psql "$DATABASE_URL" -f db/schema.sql
for f in db/0*.sql; do psql "$DATABASE_URL" -f "$f"; done

# Load today's data
python -m ingestion.run

# Load the ERSE documents: the explainer once, then the latest weekly report
python -m ingestion.erse --url https://www.erse.pt/media/ufnnnqen/ersexplica_combustiveis.pdf --kind explainer
python -m ingestion.erse
```

Create a `.env` file in the project root (it is gitignored; never commit it):

| Variable | Needed for | Notes |
|---|---|---|
| `DATABASE_URL` | everything | `postgresql://…` connection string |
| `GROQ_API_KEY` | the assistant | free tier |
| `OPENROUTER_API_KEY` | the assistant | free models only |
| `ORS_API_KEY` | routes | openrouteservice, free tier |
| `GEMINI_API_KEY` | ERSE search | embeddings and the weekly report's chart; free tier, no card. Without it, ERSE search uses full-text only |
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

python -m evals.run --pause 15                   # live suite: 39 questions, free quotas (20-30 min)
python -m evals.run --only erse                  # only the ERSE questions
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

Returns `{type, text, options, stations, route, question, cached}`: `type` is `answer`,
`clarification`, `refusal` or `unavailable`; `text` is Markdown, with the sources (DGEG,
ERSE with links) at the end; `options` are the buttons for a clarification;
`stations` are the cited stations with coordinates and price for the map; `route`
(route answers only) is the route line and, for the cited stations, the route through
each one. When a limit is reached the API returns `429` with a message for the user.

## Use it from your AI client

The five tools are an MCP server (ADR-008): `find_cheapest_nearby`,
`find_cheapest_on_route`, `check_worth_it`, `get_station_info` and `search_erse`. They are
read-only, need no account and return structured data: exact DGEG prices with their
unit and update time, distances with their kind, and an `attribution` with the sources.

**Remote** (stateless Streamable HTTP, nothing to install):

```json
{"mcpServers": {"fuel-assistant-pt": {"type": "http", "url": "https://fuel-assistant-pt.vercel.app/mcp"}}}
```

In Claude, add it as a custom connector with the URL above; in Cursor or VS Code, put
the JSON above in the MCP settings. It is free and shared, so it has its own
limits: 60 tool calls per client and 400 in total per day; over a limit a call returns
`status: "rate_limited"`.

**Local** (stdio, against your own database from `.env`):

```json
{"mcpServers": {"fuel-assistant-pt": {"command": "python", "args": ["-m", "mcp_server"],
                                      "cwd": "/path/to/fuel-assistant-pt"}}}
```

Answers written by your client's model are not checked by this project's validator
(ADR-004): the server gives exact values and their sources, and asks clients to show
both, but it cannot enforce it.

Checked in production on 2026-12-13: the five tools through the MCP SDK's HTTP client,
and through Claude as a client (custom connector).

## Known limitations

- Questions comparing with other countries ("porque é mais barato em Espanha?") are
  refused instead of answered from the ERSE documents that cover them.
- Services are reported, not filtered: "top 5 with a cafetaria" returns the 5 cheapest
  and says which have one.
- Free model quotas: a full evaluation with 3 repetitions no longer fits in one day's
  quota, so the final baseline is a single pass. When quotas run out, the site gives
  deterministic answers from the data instead of failing.

## Data and credits

- Fuel prices and stations: [DGEG, Direção-Geral de Energia e Geologia](https://precoscombustiveis.dgeg.gov.pt/).
  Prices are published by the stations themselves; the assistant shows when each price
  was last updated.
- Taxes, Preço Eficiente and price formation: [ERSE, Entidade Reguladora dos Serviços Energéticos](https://www.erse.pt/).
  Answers that use them cite the document, its date and its link.
- Routes: [openrouteservice](https://openrouteservice.org/).
- Map data: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.
  Vector tiles: [OpenFreeMap](https://openfreemap.org/), in the [OpenMapTiles](https://openmaptiles.org/) schema.
  Drawn with [Leaflet](https://leafletjs.com/) and [MapLibre GL JS](https://maplibre.org/); devices
  without WebGL get the standard OpenStreetMap raster tiles.
- Raw data: the daily DGEG responses and the ERSE PDFs are kept in a private Hugging
  Face dataset, so every table and every cited passage can be rebuilt from the original
  files (card: `docs/hf-dataset-card.md`).

This is a personal portfolio project, not affiliated with DGEG, ERSE or any fuel company.
