# ADR-008: MCP server exposing the assistant's tools

- Status: accepted
- Date: 2026-12-11

## Context
The assistant's tools (ADR-002, ADR-005) answer questions no general-purpose AI can
answer well on its own: today's fuel prices in mainland Portugal by station, the
cheapest station near a place or along a route, whether a detour is worth it, and how
prices are formed according to ERSE. Today they are reachable only through this
project's own chat (`/chat`), with this project's models.

The Model Context Protocol (MCP) is the standard way to offer tools to any AI client
(Claude, ChatGPT, Cursor, VS Code, other agents). What matters for this decision
(December 2026):
- **The 2026-07-28 specification made MCP stateless.** No handshake, no
  `Mcp-Session-Id`, no protocol sessions: every request carries its protocol version
  and client capabilities. A server can run on serverless functions, behind any load
  balancer, without shared session storage. This is what makes Vercel (ADR-007) a fit.
- **Streamable HTTP is the remote transport** (the old HTTP+SSE transport is
  deprecated); **stdio** is the local one (a client starts the server as a process).
- **The official Python SDK (`mcp` 2.x)** provides `MCPServer` (formerly FastMCP): tools
  from typed Python functions, a stateless Streamable HTTP app that mounts inside
  FastAPI, stdio, tool annotations, structured output, middleware, and an in-memory
  `Client` for tests.
- **The client is an LLM with its own reasoning.** The grounding of ADR-004 (tags, the
  validator) protects answers written by *our* models; it cannot run inside someone
  else's client. What we can control is what the tools return.
- **DGEG terms** (ADR-001): the source must be credited, the date and time of the last
  update shown, and the data reproduced faithfully. That now has to hold for data that
  leaves through MCP, read by models we do not control.
- **Free quotas behind the tools:** openrouteservice (2,000 directions and 500 matrix
  requests per day), Gemini embeddings (about 1,000 requests per day), Nominatim (1
  request per second, shared by the whole app) and DGEG itself (good manners: requests
  spaced, cached 30 minutes).

## Options considered
1. What to expose: the five tools as data / one `ask` tool that runs the whole assistant
   (validated text, our model quota) / both.
2. Where it runs: local only (stdio) / remote only (Streamable HTTP on Vercel) / both,
   from the same code.
3. Protection of the remote server: public with usage limits / a shared access key /
   OAuth 2.1 as the MCP authorization specification describes.
4. Shape of the results: the compact replies written for our model (with `next`
   instructions and tags) / structured data with an output schema, written for any client.
5. Conversation-dependent tools (`check_worth_it` uses the last search of the
   conversation): keep the dependency / make every MCP tool self-contained.

## Decision

### 1. Expose the five tools, as data
| MCP tool | Wraps | Notes |
|---|---|---|
| `find_cheapest_nearby` | `cheapest_nearby` (ADR-002) | `sort_by`: price or distance |
| `find_cheapest_on_route` | `cheapest_on_route` | stations along a driving route, with detour |
| `check_worth_it` | `cheapest_nearby` + `worth_it` | **self-contained** (see 5) |
| `get_station_info` | `find_station` + `station_details` | hours, services, address, prices |
| `search_erse` | `search_erse` (ADR-005) | passages with title, date and link |

No `ask` tool: the client is already a model, and an `ask` tool would spend this
project's small free model quota on other people's agents. The tools cost no model call.

### 2. One server, two transports
- `mcp_server/` holds one `MCPServer` with the five tools. The tools call the same
  functions as the chat agent (`agent/tools/*`); only the wrapping differs. A shared
  layer turns a place name into a location and a fuel name into a DGEG id, so the
  chat and MCP resolve "gasóleo" and "perto do NorteShopping" the same way.
- **Local:** `python -m mcp_server` runs it over stdio, for Claude Desktop, Claude Code,
  Cursor or VS Code on the developer's machine. It uses the database in `.env`.
- **Remote:** the same server is mounted at **`/mcp`** in the FastAPI app on Vercel
  (ADR-007), Streamable HTTP, **stateless** and with JSON responses: no session to keep
  between serverless invocations.
- The SDK negotiates the protocol version with each client; the server is tested with
  the official MCP Inspector and with Claude as a client.

### 3. Public, with its own usage limits
- No login: the data is public (DGEG, ERSE), and an open server is easier to try for
  anyone who reads the portfolio.
- **Limits like the chat's, counted apart** (table `usage`, ADR-007, with a new `kind`
  column `chat` / `mcp`): tool calls per IP per day (default **60**) and in total per
  day (default **400**), both settings. The IP is stored only as the salted daily hash
  of ADR-007. A call over a limit returns `status: "rate_limited"` with a clear message.
- The global limit protects the shared quotas: route and worth-it calls use
  openrouteservice, ERSE search uses Gemini, place names use Nominatim. The chat keeps
  its own counters, so a busy MCP day cannot block the web page.
- `tools/list` and other list calls are not counted (they touch no external service).
- OAuth is out of scope: there are no user accounts or private data to protect.

### 4. Structured results, written for any client
- Every tool declares an **output schema** (structured output) and returns typed data:
  station ids, names with brand, coordinates, prices as exact decimal strings with the
  unit, distances with their kind (straight line or road), and per price the **DGEG
  update time** and whether it came live or from the daily snapshot.
- Every result carries an **`attribution`** field ("Fonte: DGEG ..." / the ERSE
  document, date and link) and the server's **instructions** ask clients to show the
  source and the update time with any price, and never to round or convert prices.
  This is how the DGEG terms travel with the data, as far as an external client allows.
- No tags and no `next` instructions written for our model: a `status` (`ok`,
  `ambiguous`, `not_found`, `out_of_coverage`, `unavailable`) and, when useful, the
  options to choose from (each with coordinates, so the client can call again
  unambiguously).
- Tools are annotated as **read-only, non-destructive, idempotent and open-world**
  (they read external services), so clients can call them without asking the user to
  confirm a change.

### 5. Every MCP tool is self-contained
- Stateless means no conversation memory on the server. `check_worth_it` takes the
  place, the fuel and optionally the stations, litres and consumption, runs the nearby
  search itself and compares, in one call.
- Places can be given as a name or as **coordinates** (`latitude`, `longitude`): an
  agent that knows where the user is does not need geocoding, and a choice between
  ambiguous places is made by calling again with the chosen option's coordinates.
- The checks of ADR-004 that still apply move with the tools: off-road fuels are refused,
  station ids must belong to the search, coordinates outside mainland Portugal return
  `out_of_coverage`.

### 6. Observability and tests
- Each MCP call is logged with the tool name, status and duration (no IP, no
  coordinates, no free text from the client), and counted in the report of usage.
  Langfuse stays for the chat (ADR-007): an MCP call has no model to trace.
- Unit tests call the server through the SDK's in-memory `Client`: the five tools are
  listed with their schemas and annotations, each returns valid structured data with
  its attribution, limits block with a clear error, and coordinates and names give the
  same stations. External services are faked, as in the other tests.
- A short manual check with the MCP Inspector and with Claude as a client is recorded
  in the README before the endpoint is announced.

## Implementation plan
1. **Shared layer and local server:** the five MCP tools over stdio, structured
   results, tests with the in-memory client. Nothing deployed.
2. **Remote server:** mount at `/mcp` on Vercel (stateless), the `kind` column and the
   MCP limits, logging. Checked with the Inspector against production.
3. **Docs:** README section "Use it from your AI client" (Claude, Cursor, VS Code
   configuration), the portfolio card, and this ADR set to accepted with the results.

### As built (stages 1 to 3, 2026-12-11 to 2026-12-13)
Stage 1:
- `mcp_server/`: `server.py` (the five tools, `Services` for everything external),
  `schemas.py` (the output models), `__main__.py` (`python -m mcp_server`, stdio).
- Fuels are read by the chat's own `fuel_id` and `off_road`; places by the chat's
  `geocode`, whose coverage check also applies to coordinates.
- Added while building, beyond the plan: `get_station_info` takes a `station_id` (from
  any result or from its own options, so a choice never loops) and `at_time` / `day`
  ("is it open at 24:00?"), answered by the same code as the chat's `{open}` tag
  (ADR-004); route results leave out the map line (1,000 points no client needs).
- Each call is logged with tool, status and seconds only. An unexpected error returns
  status `unavailable`, never a protocol error.
- 13 tests through the in-memory client; a stdio smoke test listed the tools and ran a
  search against the local database.

Stage 2 (`mcp_server/http.py`, `server/limits.py`, `db/008_usage_kind.sql`):
- `/mcp` is a plain ASGI route of the FastAPI app. Every request gets its own session
  manager, run for that request only: a mounted app's lifespan is not run by FastAPI,
  and a serverless function may not run one either, so nothing depends on it.
- Spec 2026-07-28 (stateless): no `initialize` handshake; each request carries the
  protocol version and the client's capabilities, which the SDK checks.
- Limits: `usage.kind` (`chat` / `mcp`, part of the primary key). The caller's IP is put
  in a context variable for the request; the tools, run in a worker thread, inherit it.
  Every call that runs is counted; a refused call is not.
- No DNS-rebinding check: it protects servers on a user's own machine from web pages;
  this one is public, read-only and keeps no session or cookie.
- 5 tests with the SDK's own HTTP client against the app (no network), one of them on
  the test database for the limits.

Stage 3: README section "Use it from your AI client". The manual check against
production (MCP Inspector, Claude as a client) is done after the deploy.

## Consequences
- **Easier:**
  - Any MCP client can use live Portuguese fuel prices and ERSE explanations, with
    sources, at no model cost to this project.
  - The tools are reused, not copied: one change reaches the chat and MCP.
  - Stateless MCP runs on the same free Vercel function as the API.
- **Harder:**
  - Answers written by external models are not validated by ADR-004: a client may
    still round a price or forget the source. Mitigation: exact values, attribution in
    every result, server instructions; this limit is stated in the README.
  - A second public surface to protect and to keep within the free quotas.
  - The protocol and the SDK move fast (four specification revisions in 18 months):
    the SDK version is pinned and updated on purpose.
- **Monitor:** MCP calls per day and per tool, limit hits, errors per tool, and the
  share of openrouteservice and Gemini quota used by MCP.
- **Revisit if:**
  - MCP traffic regularly hits the global limit (raise it, or require a key);
  - a client misuses the data (add the key of option 3);
  - the next specification (planned for 2027-03-30) changes the transport again;
  - an `ask` tool becomes affordable (paid model credits).
