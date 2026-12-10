# ADR-003: Models and router

- Status: accepted
- Date: 2026-12-09 (proposed) · 2026-12-10 (accepted, after the first evaluation runs)

## Context
Each question costs 2 to 4 model calls (tool selection, tool results, final answer),
plus one per validation retry (ADR-004). Free tiers are limited per model and change
often:
- Groq: limits per model (e.g. 8,000 tokens per minute on GPT-OSS 20B), reported to
  drop to 100 requests per model per day from 14 December 2026;
- OpenRouter ":free" models: about 50 requests per day for the whole account, 1,000
  after a one-time purchase of 10 USD of credits;
- Cerebras no longer has a free tier.

No single free provider can carry the assistant, and catalogs change several times
a year.

Two different failures need two different remedies:
- availability (429 quota, 5xx, timeout) -> the same request on another provider;
- quality (the answer fails the grounding validator) -> retry, then a larger model.

Production hosting has little RAM (ADR-007), so a local model cannot be relied on
there. The development machine has 32 GB of RAM and no GPU, and sits behind a
corporate proxy that inspects TLS.

## Options considered
1. Quality ladder: one model / two rungs (medium -> large) / three rungs (small ->
   medium -> large).
2. Availability: one provider / a chain of providers with LangChain's
   ModelFallbackMiddleware.
3. Local model (Ollama): also in production / development only.
4. Model names: in code / in a configuration file.
5. Conversation memory:
   - A: the whole message history, tool results included;
   - B: a small structured state per conversation (last turns without facts, last
     search, pending choice, known places), stored in the database;
   - C: none (every message is a new question).
6. Token cost per call: as it comes / a measured budget for the fixed context and a
   prompt the providers can cache.
7. Quota protection: none / an answer cache (+ a per-user daily limit in ADR-007).
8. Data use by free providers: acceptable or not for this data.

## Decision
1. **Two rungs, all open-weight models:**
   - rung 1 (`medium`), every question;
   - rung 2 (`large`), when rung 1 fails validation twice (ADR-004) **or** when
     every provider of rung 1 fails.

   The router is this ladder: questions start on rung 1 and only climb on failure.
   There is no separate classifier. Each rung gets two attempts: the first answer,
   and one rewrite with the validator's errors.
2. **Availability chain per rung** (ModelFallbackMiddleware), in `models.yaml`:
   - rung 1: Groq Qwen3.8 27B -> OpenRouter Nemotron 3.5 Lightning -> OpenRouter
     Gemma 4 31B -> Groq GPT-OSS 20B;
   - rung 2: Groq GPT-OSS 120B -> OpenRouter Nemotron 3.5 Super.

   Rules, checked by `tests/test_models.py`:
   - every rung has at least two providers, so one provider's outage never empties
     a rung;
   - Groq comes first (fastest, and its prompt cache does not count toward the limits).

   The same model on every provider was the first choice, for consistent behaviour,
   but the free catalogs no longer allow it. Different models in one chain are
   acceptable because the validator (ADR-004) checks every answer, whoever wrote it.
   - **Timeout: 10 s per model, no retries inside a provider.** A healthy model
     answers in 1-3 s; a slower one is congested, and the next one in the chain is
     faster than waiting (the first runs, with 30 s, saw turns of 40 s).
   - When every provider of the last rung fails, the deterministic fallback
     (ADR-004) answers.
   - `python -m agent.check_models` calls every model once and reports which are up.
3. **Local model for development only:** Qwen3 8B in Ollama (Q4, about 5-6 GB of
   RAM), switched on with `MODEL_PROFILE=local`. Evaluations run against the
   production APIs (ADR-006), because the local model behaves differently.
4. **Model names live in `models.yaml`** (provider, model id, rung, order), never
   in code. Changing a model is a config change; tests check the rules, not the names.
5. **Conversation memory, option B** (`agent/memory.py`, `agent/conversation.py`),
   in the `conversation` table (`db/003_conversation.sql`), one JSON document per
   conversation:
   - **turns:** the last 3 question/answer pairs. Answers are kept **without facts**:
     station names stay, and prices, distances and hours become placeholders
     (`[preço]`). The model understands "compensa ir lá?" but has no old price to
     copy; ADR-004 rules 5 and 6 reject answers that try.
   - **last search:** the last `find_cheapest_nearby` result, which "compensa ir lá?"
     compares against.
   - **pending choice:** the options of an unanswered clarification, with their
     coordinates. A click on an option is resolved **by code**: the original
     question is asked again with that place, so the model never has to choose.
   - **known places:** up to 5 places already resolved in the conversation, reused
     without asking "qual deles?" twice.
   - A conversation idle for 1 hour starts fresh; the daily ingestion job deletes
     conversations idle for over a day.

   `assistant.ask` stays single-turn (easy to test and evaluate); memory lives in
   `conversation.converse`.
6. **Token budget and prompt caching.** The system prompt and the tool schemas go
   with every call and were 83% of a question's tokens. So:
   - **The system prompt is a constant**: no date, no time, nothing per user.
     Time-dependent facts ("aberto agora") come from the tools. An identical prefix
     can be served from the providers' prompt cache (on Groq, cached tokens do not
     count toward the rate limits).
   - **Tool arguments are short and free-text**: the fuel is passed as the user said
     it ("gasóleo", "98") and normalised in code (ADR-004), instead of a 12-value
     enum repeated in three schemas.
   - **A budget for the fixed context**, enforced by `tests/test_token_budget.py`:
     1,600 tokens (measured on 2026-12-10: prompt 765 + schemas 729 = 1,494, down
     from 2,073). `python -m agent.token_budget` prints where the tokens go, with
     real tool results.
   - Every turn records the tokens in, out and **served from the prompt cache**, as
     reported by the providers; the evaluation report sums them (ADR-006).
7. **Answer cache** (`agent/answer_cache.py`, table `answer_cache`,
   `db/004_answer_cache.sql`):
   - **only the first question of a conversation**: follow-ups and clicks depend on
     the conversation;
   - **key:** the question normalised (lowercase, no accents, no punctuation), plus
     the shared location rounded to 3 decimals (~100 m) when there is one;
   - **stored:** the validated answer with its tags **and the tool results**. On a
     hit the Evidence is rebuilt, the answer is rendered again, and the conversation
     memory gets the same state as if the tools had run;
   - **never cached:** the deterministic fallback, `unavailable` answers, and
     answers with `{hours}` ("aberto agora" changes by the minute);
   - **30 minutes**, the same as the live price cache, so a cached answer is never
     older than the prices it would have used. Expired rows are deleted on write;
   - off in evaluations and tests (`use_cache=False`): they measure the models.

   A per-user daily limit is decided in ADR-007.
8. **Data use:** questions contain no personal data, so free tiers that may log
   prompts are acceptable. **The models never receive coordinates**: the user's
   shared location stays on the server and is used only by the tools (database,
   DGEG, OpenRouteService); the model sees place names and "here".
9. **Network:** `truststore` makes Python use the operating system's certificate
   store (`agent/__init__.py`), so HTTPS works behind proxies that re-sign
   certificates (the corporate network) and still verifies every certificate.
   Provider errors are reported by their root cause, with account ids removed
   (`agent/errors.py`).

## Consequences
- **Easier:**
  - Zero cost.
  - No vendor lock-in: open weights can move to a paid GPU later without
    changing the code.
  - Providers can be swapped by editing YAML; `check_models` says which are up.
  - Quality escalation reuses the validator, so mixed models in a chain are safe.
  - Follow-ups and clarification clicks work without the model seeing old facts.
  - Repeated questions cost no model calls.
- **Harder:**
  - Free quotas cap daily traffic, so the answer cache and the ADR-007 limits matter.
  - Different models in one chain answer in slightly different styles.
  - Two providers mean two API keys.
  - The memory state, the answer cache and the prompt are three things that must
    stay consistent with the validator (tests cover each).
- **Monitor:** until there is production traffic, every turn's trace and the
  evaluation report (ADR-006) record the model that answered, whether the chain fell
  back, validator rejections, provider errors, tokens (including cached) and time.
  Production observability (Langfuse: calls, 429s and latency per provider, rung-2
  and fallback rates, cache hit rate) is decided in ADR-007.
- **Revisit if:**
  - rung 2 handles more than 20% of questions (rung 1 is too weak);
  - Groq's free tier drops to 100 requests per model per day (announced for
    14 December 2026): the chain may need paid OpenRouter credits or another provider;
  - the share of input tokens served from the prompt cache stays near 0%;
  - a better open model appears in the free catalogs;
  - daily traffic exceeds the free quotas.