# ADR-004: Answer format and grounding validator

- Status: accepted
- Date: 2026-12-09 · updated 2026-12-10 (rules 5 and 6, tool contract, memory, evaluation results) · 2026-12-11 (rule 7, `{doc}` from ADR-005; `{open}` and rule 8)

## Context
The assistant must never show a price, station or distance that did not come from
a tool in the current turn. DGEG reuse terms also require the source and the
last-update time next to every price.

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
6. Tool contract: trust the model's arguments / check in code what the model could
   get wrong (places, fuels, numbers the user never said).

## Decision
1. **Four response types:**
   - `answer`
   - `clarification`
   - `refusal`: out of scope
   - `unavailable`: in scope, but the data could not be obtained, e.g. DGEG or
     OpenRouteService failed

   The model states the type on the first line of its final message:
   `TYPE: answer | clarification | refusal | unavailable`.
2. **Text with tags (option C).** The model never types a price, distance, time,
   amount of money, opening hours or address. It writes tags, and the application
   renders them from the tool results of the current turn:

   | Tag | Rendered as |
   |---|---|
   | `{station:<station_id>}` | **station name (brand)** |
   | `{price:<station_id>:<fuel_id>}` | "**1,919 €/l** (DGEG, atualizado 07/12 às 23:05)" |
   | `{distance:<station_id>}` | "4,0 km em linha reta" or "ao km 12,3 do percurso" |
   | `{detour:<station_id>}` | "+4,0 km, +9 min de desvio" |
   | `{worth:<station_id>}` | "Compensa ir ao **PRIO Y**: poupas **3,81 €** líquidos face ao **GALP X** (o mais perto de Matosinhos), mais 6 min de caminho (ida e volta); contas com 40 l e 6,5 l/100 km (valores assumidos)", a whole sentence written alone |
   | `{hours:<station_id>}` | "07:00-23:00 (aberto agora)" |
   | `{open:<station_id>}` | "Não, o **PRIO Y** está fechado hoje à meia-noite (hoje: 07:00-23:00)", a whole sentence written alone; only when the question names a time |
   | `{services:<station_id>}` | "WC, Cafetaria" or "nenhum serviço registado na DGEG" |
   | `{address:<station_id>}` | "Estrada da Circunvalação, 12033, Porto" |
   | `{doc:<chunk_id>}` | "[1]", at the end of a sentence taken from an ERSE passage; below the answer, "Fontes ERSE: [1] title, date: link" (ADR-005) |

   - **Tag values are neutral fragments** (no lead-in words such as "horário de
     hoje:"), so the model's sentence around them reads naturally. The first runs
     showed "tem hoje os seguintes horários: horário de hoje: ..." with lead-ins.
   - **`{worth}` always says from where and against which station**, and which
     values were assumed. A bare "compensa" left the user asking "compensa ir de onde?".
   - **`{open}` says yes or no, computed by code.** When the question names a time
     ("aberta até à meia-noite?", "e no domingo às 9h?"), `get_station_info` reads the
     time and the day from the user's own words (`agent/tools/hours.py`; midnight is
     24:00, the end of the day) and decides open / closes exactly then / closed /
     unknown from DGEG's hours for that day. The model only places the tag. Added on
     2026-12-11: the model answered "Sim, está aberta até à meia-noite" next to
     `{hours}` showing 07:00-23:00; the validator checked the hours, not the "Sim".
   - Place names the user typed may be written as plain text.
   - The source line (DGEG, OSM, ORS attribution) is appended by the application,
     never by the model, and only for the kinds of facts actually shown.
3. **The validator rejects an answer when:**
   1. a tag refers to a record that no tool returned in this turn;
   2. a number with a unit (€, €/l, cênt., %, km, min, l, l/100) or a clock time (23:00)
      appears outside a tag. Exception (ADR-005): a sentence that cites an ERSE passage
      with `{doc:ID}` may type numbers, but every number in it must be printed in the
      cited passage ("0,43160" and "0.43160" count as the same); a number the model
      computed or converted is rejected;
   3. the type is inconsistent:
      - `clarification` when the tools returned a clear result (asking is allowed
        when a result is ambiguous, an input is missing, or before any search);
      - `refusal` that contains price, distance, detour, worth or hours tags;
      - `unavailable` without a tool result that reports `unavailable`;
      - `answer` that has tool data but cites none of it with tags;
   4. the `TYPE:` line is missing or invalid;
   5. **any `[bracketed placeholder]`** appears: conversation memory (ADR-003) keeps
      old answers with `[preço]` instead of the price; a model that copies one, or
      invents its own ("[avaliação de compensação]"), is rejected. Markdown links
      are not affected;
   6. **`answer` with no tool call in this turn:** earlier answers are not data. A
      model once answered "compensa" from memory, with no tool at all.
   7. **the text reads badly once the tags are filled in** (`agent/answer/style.py`,
      checked after rules 1-6): `|` separators or tables; a station name typed next to
      its `{station}` tag; the same words twice in a row ("+6 min de desvio de desvio");
      a doubled preposition ("a ao km 2,5"); a sentence that starts in lowercase; a
      `{worth}` tag inside a sentence (it is a whole sentence that names the station,
      written alone: `{worth:ID}.`). Added on 2026-12-11: the first judge calibration
      (ADR-006) showed that the LLM judge passes this broken text, so it is checked
      deterministically instead. `{open}` is a whole sentence too;
   8. **the question names a time but the answer has no `{open:ID}`** (added on
      2026-12-11): only the tag may say whether the station is open then.

   Errors are written for the model ("tag {price:1:2101} refers to data no tool
   returned in this turn"), so a retry can fix them.
4. **On failure, in this order:**
   1. retry once, sending the model the validator's exact errors;
   2. escalate to the next, larger rung (ADR-003);
   3. deterministic fallback: a fixed Portuguese template filled from the tool
      results, with no model text.

   Unvalidated text is never shown. Every rejection is recorded in the turn's trace
   with the model that wrote it, and summarised in the evaluation report (ADR-006).
   Production logging (Langfuse) is decided in ADR-007.
5. **Scope:**
   - The system prompt lists what is in scope (prices, stations, routes, the
     worth-it calculation, supermarket stations included) and asks for a `refusal`
     otherwise.
   - The evaluation cases `refuse-01..05` measure it.
   - An input classifier is added only if the evaluations show leaks.
   - The agent has no web access, only its own tools.
6. **Tool contract: what the model can get wrong is checked in code**
   (`agent/agent_tools.py`):
   - **Places are required arguments**, with `"here"` for the user's own location.
     Models skip optional arguments (the first runs called with `place=None` and
     then asked the user where, although the question named the place).
   - **Fuels are free text**, normalised in code ("gasóleo", "diesel" ->
     gasóleo simples; "98" -> gasolina 98). Without a variant, the plain fuel is used
     and the answer says so ("Assumi gasóleo simples"). Off-road fuels (agricultural,
     coloured, heating diesel) are **refused in code** before any search, with an
     instruction to answer with `refusal`: illegal use no longer depends on the prompt.
   - **Numbers the user did not write are ignored.** Litres and consumption passed
     to `check_worth_it` are used only if they appear in the user's message;
     otherwise the defaults are used and flagged as assumed (a model had invented
     50 litres).
   - **Station ids must come from the last search**; invented ids get an error that
     lists the valid ones.
   - **A station name and its place are searched together** ("Intermarché" +
     "Arganil"), and a number in the name ("Matosinhos 2") wins over its siblings.
   - **Every tool result has a `status` and a `next`** instruction ("ambiguous ->
     reply with TYPE: clarification"), and unexpected errors become `unavailable`
     instead of a crash.
7. **The prompt teaches by example.** Six short examples (answer, follow-up,
   station, clarification, ERSE citation, refusal), each of which must itself pass the validator
   (`tests/test_prompts.py`) and none of which may repeat an evaluation question
   (`tests/test_evals_dataset.py`): small models copied the examples literally.

## Consequences
- **Easier:**
  - Hallucinated prices and stations are impossible by construction.
  - DGEG attribution is always present.
  - It works with any model that can call tools, so mixed chains are safe (ADR-003).
  - Validation is deterministic and cheap.
- **Harder:**
  - The prompt must teach the tag syntax, so few-shot examples are needed.
  - Small models sometimes misuse tags, which costs retries.
  - The renderer must cover every tag type, and its wording shapes the sentence the
    model writes around it.
- **Results so far** (evaluation runs of 2026-12-10, ADR-006): 25/30, then 28/30
  questions pass after the fixes above; no unvalidated text was shown in any run.
- **Monitor:** validation failure rate per model and per rule, how often the
  deterministic fallback is used, and false refusals in the evaluations.
- **Revisit if:**
  - the fallback is used on more than 5% of answers;
  - native structured output becomes reliable across the chosen free models;
  - the evaluations show scope leaks, in which case add the input classifier.