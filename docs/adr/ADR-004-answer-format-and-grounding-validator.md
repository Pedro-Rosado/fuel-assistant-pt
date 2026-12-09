# ADR-004: Answer format and grounding validator

- Status: accepted
- Date: 2026-12-09

## Context
The assistant must never show a price, station or distance that did not come from
a tool in the current conversation. DGEG reuse terms also require the source and
the last-update time next to every price.

The models are free and interchangeable (ADR-003), and some are small. LangChain's
native structured output (`response_format` with `ToolStrategy` or
`ProviderStrategy`) has documented problems when combined with tools, and some free
models do not support it. So the design cannot depend on it.

## Options considered
1. Response types:
   - three (answer, clarification, refusal);
   - four (adding "unavailable" for when tools fail).
2. Format:
   - A: free text, validated by parsing numbers and names;
   - B: a structured object through `response_format`;
   - C: text in which every fact is a **tag** that the application replaces with
     the tool's real value.
3. Validation scope: tags only, or tags plus a check for free-typed numbers and
   for the consistency of the response type.
4. On validation failure: show with a warning / retry / escalate to a bigger
   model / deterministic fallback.
5. Scope and refusals: system prompt only / an input classifier / prompt plus
   evaluations, adding a classifier only if the evaluations show leaks.

## Decision
1. **Four response types:**
   - `answer`
   - `clarification`
   - `refusal`: out of scope
   - `unavailable`: in scope, but the data could not be obtained, e.g. DGEG or
     OpenRouteService failed

   The model states the type on the first line of its final message:
   `TYPE: answer | clarification | refusal | unavailable`.
2. **Text with tags (option C).** The model never types a price, station name,
   distance or amount of money. It writes tags, and the application renders them
   from the tool results of the current turn:

   | Tag | Rendered as |
   |---|---|
   | `{station:<station_id>}` | station name (brand) |
   | `{price:<station_id>:<fuel_id>}` | "1,919 €/l (DGEG, atualizado 07/12 às 23:05)" |
   | `{distance:<station_id>}` | "3,96 km em linha reta" or "5,4 km por estrada" |
   | `{detour:<station_id>}` | "+4,0 km, +9 min de desvio" |
   | `{worth:<station_id>}` | "poupas 5,15 € (40 l, 6,5 l/100 km assumidos), +12 min" |

   - Place names the user typed may be written as plain text.
   - The source line (DGEG, OSM/ORS attribution) is appended by the application,
     never by the model.
3. **The validator rejects an answer when:**
   1. a tag refers to a record that no tool returned in this turn;
   2. a number with a unit (€, €/l, km, min, l) appears outside a tag;
   3. the type is inconsistent:
      - `clarification` without an ambiguous or missing-input tool result;
      - `refusal` that contains price tags;
      - `unavailable` without a tool result that reports `unavailable`;
   4. the `TYPE:` line is missing or invalid.
4. **On failure, in this order:**
   1. retry once, sending the model the validator's exact errors;
   2. escalate to the next, larger model in the fallback chain (ADR-003);
   3. deterministic fallback: a fixed Portuguese template filled from the tool
      results, with no model text.

   Unvalidated text is never shown. Every failure is logged with the model name
   (Langfuse), as input to ADR-003.
5. **Scope:**
   - The system prompt lists what is in scope (prices, stations, routes, the
     worth-it calculation, ERSE regulatory context) and asks for a `refusal`
     otherwise.
   - The evaluation cases `refuse-01..05` measure it.
   - An input classifier is added only if the evaluations show leaks.
   - The agent has no web access, only its own tools.

## Consequences
- **Easier:**
  - Hallucinated prices and stations are impossible by construction.
  - DGEG attribution is always present.
  - It works with any model that can call tools.
  - Validation is deterministic and cheap.
- **Harder:**
  - The prompt must teach the tag syntax, so few-shot examples are needed.
  - Small models will sometimes misuse tags, which costs retries.
  - The renderer must cover every tag type.
- **Monitor:** validation failure rate per model and per rule, how often the
  deterministic fallback is used, and false refusals in the evaluations.
- **Revisit if:**
  - the fallback is used on more than 5% of answers;
  - native structured output becomes reliable across the chosen free models;
  - the evaluations show scope leaks, in which case add the input classifier.