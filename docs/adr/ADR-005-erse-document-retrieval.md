# ADR-005: ERSE document retrieval (RAG) with checked citations

- Status: accepted, implemented
- Date: 2026-12-11

Implemented in four stages: (1) tables, extraction and the weekly job; (2) the hybrid
search; (3) the `{doc}` tag, the number check and the sources; (4) `search_erse` as an
agent tool, the prompt and the evaluation questions.

## Context
Users also ask how fuel prices are formed: "quanto do preço são impostos?", "o que é o
ISP?", "há margens máximas?", "porque é mais caro do que em Espanha?". Today these are
refused on purpose (evaluation cases `erse-01..04`), because the assistant only knows
what its tools return and no tool covers regulation or taxes.

What the sources look like (December 2026):
- **ERSE weekly report** ("Relatório semanal de supervisão dos preços"), a PDF
  published every Monday: the **Preço Eficiente** of gasolina 95 and gasóleo simples
  (a weekly reference built from international quotes of refined products, freight,
  logistics, reserves, biofuels, retail and taxes; ERSE states it is not a regulated,
  maximum or recommended price), its breakdown, the ISP rates in force and how the
  prices at the pump compared with it.
- **ISP changes almost every week.** In 2026 the government revises the ISP on petrol
  and diesel by portaria nearly weekly (temporary and extraordinary discount), so any
  document with tax figures goes out of date within days. The weekly report already
  summarises the rates in force, with the portaria that set them.
- **Stable explainers:** ERSExplica "20 Perguntas & 20 Respostas" on how road-fuel
  prices are formed, and the ERSE study "Formação e evolução dos preços dos
  combustíveis rodoviários em Portugal continental" (with an annex on taxation and the
  conclusion that there are no grounds to set maximum margins).
- **Free embeddings:** Google's `gemini-embedding-001` has a free tier with no card
  (about 100 requests per minute, 1000 per day), multilingual. Free-tier users report
  occasional unexpected 429 errors, so it cannot be the only way to search. Local
  embedding models do not fit the Vercel bundle (500 MB) comfortably.
- **The validator (ADR-004) forbids numbers typed by hand.** Answers about taxes are
  made of numbers ("o ISP do gasóleo é ... €/l"), which come from documents, not from
  tools with ids, so the current tags cannot express them.

## Options considered
1. Corpus: stable explainers only / explainers + the latest weekly report / plus every
   weekly ISP portaria.
2. Numbers from documents: no numbers (qualitative answers only) / the model cites a
   chunk and every number in the sentence must appear in it / a tag that prints a
   literal excerpt.
3. Search: Postgres full-text only / hybrid full-text + vectors (free Gemini
   embeddings) with a full-text fallback / hybrid plus a reranker.
4. Evaluation: new questions in `questions.yaml` / a retrieval metric (recall@k) /
   the LLM judge on faithfulness.

## Decision

### 1. Corpus: explainers + the latest weekly report
| Document | Kind | Refreshed |
|---|---|---|
| ERSExplica "20 Perguntas & 20 Respostas" (price formation) | `explainer` | by hand, when ERSE publishes a new edition |
| ERSE study on the formation and evolution of road-fuel prices | `study` | by hand |
| ERSE weekly price-supervision report (latest only) | `weekly_report` | every Monday (GitHub Actions) |

- Only the **latest** weekly report is searchable; the previous one is marked
  `superseded` and kept for reproducibility, never returned. ISP portarias are not
  ingested: the weekly report states the rates in force and cites the portaria.
- The PDFs are kept in the Hugging Face raw layer (ADR-001), so every chunk can be
  rebuilt from the original file.
- Every chunk carries its document's title, URL, publication date and, for the weekly
  report, the week it covers. The answer always shows them.

### 2. Storage (Neon, with `pgvector`)
```
erse_document(doc_id PK, kind, title, url, published_on, period_start, period_end,
              superseded bool, sha256, ingested_at)
erse_chunk(chunk_id PK, doc_id FK, ordinal, heading, page, text,
           tsv tsvector GENERATED (heading weighted A, text D, config pt_unaccent),
           embedding vector(768))
GIN index on tsv; HNSW index on embedding (cosine).
```
Chunking follows the document's structure: one chunk per question in ERSExplica, one
per section (split at about 400 tokens, 50 tokens of overlap) in the study and the
weekly report. Tables of the weekly report become one line per row ("Gasóleo simples:
cotação ..., ISP ..., IVA ...") so their numbers stay next to their labels.

### 3. Search: hybrid, with a full-text fallback
A new tool, `search_erse(question)`:
1. full-text with accents ignored (text search configuration `pt_unaccent`), top 20.
   Each question word scores ln(N / passages that contain it), double when it is in the
   heading. Postgres' `ts_rank_cd` was tried first and rejected: it has no IDF, and in
   this corpus every passage says "preço" and "combustíveis", so those words decided the
   ranking ("quanto do preço são impostos?" returned the price tables, not the answer on
   taxes);
2. vectors: the question embedded with `gemini-embedding-001`
   (`task_type=RETRIEVAL_QUERY`, 768 dimensions, 3 s timeout), top 20 by cosine;
3. fused with Reciprocal Rank Fusion (k = 60); the top 5 chunks go to the model with
   `chunk_id`, title, date and text.

If the embedding call fails, the tool uses full-text alone and records it in the trace
(same idea as the provider fallback chain of ADR-003). The SQL uses CTEs, never
sub-selects. No reranker: no reliable free one exists today, and with a few hundred
chunks RRF is enough; the evaluation decides whether one is needed later.

Embeddings are called over plain HTTP (`httpx`), not through an SDK, to keep the
Vercel bundle small. The documents are embedded by the weekly job
(`task_type=RETRIEVAL_DOCUMENT`), within the free per-minute limit. The key
`GEMINI_API_KEY` lives in `.env`, Vercel and GitHub secrets only.

### 4. Answers: cite, and every number must be in the cited text
- New tag `{doc:CHUNK_ID}`, placed at the end of the sentence it supports. It renders
  as a numbered reference ("[1]"), and the source line lists each cited document with
  its date and link: "ERSE, relatório semanal de 30/11 a 06/12/2026".
- **New validator rule (extends rule 2 of ADR-004):** in a sentence that ends with
  `{doc:ID}`, numbers are allowed, but every number in it (with or without unit,
  percentages included) must appear in the text of the cited chunk(s), after
  normalising "0,43160" / "0.43160" and spaces. A number the model computed or
  remembered is rejected with the reason, like any other error. Sentences without a
  `{doc}` tag keep rule 2 unchanged.
- Rule 1 applies to `{doc}` too: the chunk must have been returned by `search_erse`
  in this turn.
- An `answer` built from `search_erse` must cite at least one chunk.
- The weekly report's facts are dated: if the latest report is more than 14 days old
  (the weekly job failed), the tool says so and the source line adds
  "(pode estar desatualizado)".

### 5. Scope changes
- Questions on taxes, the Preço Eficiente, margins and price formation move from
  `refusal` to `answer`, through `search_erse` only.
- Still refused: future prices ("vai subir?"), advice on what to buy, and anything
  the documents do not cover. If `search_erse` returns nothing relevant, the model
  says it did not find it in the ERSE documents; it never answers from memory.

### 6. Evaluation
- `erse-01..04` change from refusal to answer: `search_erse` called, at least one
  `{doc}` tag, no fallback, and the cited chunk comes from the expected document kind.
- About 8 new questions: the ISP in force, IVA, what the Preço Eficiente is, this
  week's Preço Eficiente, maximum margins, "sobe mais depressa do que desce?",
  Portugal vs Spain, biofuels; plus one that stays a refusal (a future price).
- No retrieval metric (recall@k) for now: it is added if the evaluation shows answers
  that fail because the right chunk was not found.

## Consequences
- A new data pipeline (weekly GitHub Actions job: find the latest report on ERSE's
  site, download, extract, chunk, embed, upsert). If ERSE changes its page, the job
  fails and emails; the assistant keeps the previous report and shows its date.
- `pgvector` is enabled on Neon; two new tables; one new secret (`GEMINI_API_KEY`).
- The system prompt grows by one tool, one tag and one example: the fixed context is
  now 1,804 tokens (prompt 947 + schemas 857), and the budget in
  `tests/test_token_budget.py` went from 1,600 to 1,825. Each passage sent to the model is
  cut near 1,200 characters, between words, so a number is never cut in half; the
  validator checks against the full passage.
- PDF extraction is the main quality risk (tables of the weekly report). Mitigation:
  tests on a stored copy of a real report check that the extracted rows keep each
  number next to its label.
- ADR-004 is amended: rule 2 gains the `{doc}` exception and rule 1 covers `{doc}`.
- The answer shows short excerpts paraphrased by the model, always with the
  document, date and link; ERSE is credited in the source line and in the README.