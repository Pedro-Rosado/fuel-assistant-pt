"""search_erse (ADR-005): the ERSE passages that best answer a question.

    search_erse(conn, "quanto do preço do gasóleo são impostos?")
        -> ErseSearchResult(chunks=[desagregação do Preço Eficiente (Gasóleo), síntese ponto 2, ...])

Two searches over the current documents (superseded weekly reports are ignored):
  1. full-text, Portuguese, accents ignored (db/007): every question word may match,
     each worth its rarity (IDF) and double in the heading, so a long question still
     finds passages and common words ("preço") do not decide;
  2. vectors: the question embedded with Gemini (RETRIEVAL_QUERY) against the passages,
     by cosine distance. Finds paraphrases full-text misses ("país vizinho" ~ "Espanha").
Their rankings are fused with Reciprocal Rank Fusion: score = sum of 1 / (k + rank).
If the embedding call fails (no key, quota, more than 3 s), full-text alone is used and
the result says so, like the provider fallback chain of ADR-003.

Try it on the data you loaded:  python -m agent.tools.erse_search "o que é o ISP?"
"""

from __future__ import annotations

import logging
import sys
from datetime import date, timedelta

import httpx
import psycopg
from psycopg.rows import dict_row

from agent import config
from agent.embeddings import EmbeddingError, embed
from agent.tools.schemas import ErseChunk, ErseSearchResult

log = logging.getLogger(__name__)

# Every CTE reads the current passages once; no sub-selects. %(vector)s is NULL when
# the embedding failed: the vector CTE then returns nothing and full-text decides alone.
#
# Full-text ranking: Postgres' ts_rank has no IDF, so in a corpus where every passage
# says "preço" and "combustíveis" those words decided the ranking. Here each question
# word is worth ln(N / passages containing it), so rare words ("Espanha", "margens",
# "foguete") decide; a word found in the heading (weight A) counts double.
_SEARCH_SQL = """
WITH current_chunks AS (
    SELECT c.chunk_id, c.tsv, c.embedding
    FROM erse_chunk AS c
    JOIN erse_document AS d ON d.doc_id = c.doc_id
    WHERE NOT d.superseded
),
total AS (
    SELECT count(*) AS n FROM current_chunks
),
terms AS (                       -- the question's stems, without question words
    SELECT unnest(tsvector_to_array(to_tsvector('pt_unaccent', %(question)s))) AS lexeme
    EXCEPT
    SELECT unnest(tsvector_to_array(to_tsvector('pt_unaccent', %(ignored)s)))
),
doc_freq AS (
    SELECT t.lexeme, count(cc.chunk_id) AS n
    FROM terms AS t
    JOIN current_chunks AS cc ON cc.tsv @@ quote_literal(t.lexeme)::tsquery
    GROUP BY t.lexeme
),
by_text AS (
    SELECT cc.chunk_id,
           row_number() OVER (ORDER BY sum(ln(tot.n::numeric / df.n)
                                           * CASE WHEN cc.tsv @@ (quote_literal(df.lexeme) || ':A')::tsquery
                                                  THEN 2 ELSE 1 END) DESC,
                                       cc.chunk_id) AS rank
    FROM current_chunks AS cc
    JOIN doc_freq AS df ON cc.tsv @@ quote_literal(df.lexeme)::tsquery
    CROSS JOIN total AS tot
    GROUP BY cc.chunk_id
    ORDER BY rank
    LIMIT %(candidates)s
),
by_vector AS (
    SELECT cc.chunk_id,
           row_number() OVER (ORDER BY cc.embedding <=> %(vector)s::vector, cc.chunk_id) AS rank
    FROM current_chunks AS cc
    WHERE %(vector)s::vector IS NOT NULL AND cc.embedding IS NOT NULL
    ORDER BY rank
    LIMIT %(candidates)s
),
ranks AS (
    SELECT chunk_id, rank FROM by_text
    UNION ALL
    SELECT chunk_id, rank FROM by_vector
),
fused AS (
    SELECT r.chunk_id, sum(1.0 / (%(rrf_k)s + r.rank)) AS score
    FROM ranks AS r
    GROUP BY r.chunk_id
    ORDER BY score DESC, r.chunk_id
    LIMIT %(results)s
)
SELECT c.chunk_id, d.kind, d.title, d.url, d.published_on, d.period_start, d.period_end,
       c.heading, c.text, f.score
FROM fused AS f
JOIN erse_chunk AS c ON c.chunk_id = f.chunk_id
JOIN erse_document AS d ON d.doc_id = c.doc_id
ORDER BY f.score DESC, c.chunk_id
"""

# Question words: in a question they carry no topic ("quanto" matched "Quanto tempo demora...")
QUESTION_WORDS = "quanto quanta quantos quantas qual quais como porque porquê onde quem quando é são há"

_LATEST_WEEK_SQL = """
SELECT max(period_end)
FROM erse_document
WHERE kind = 'weekly_report' AND NOT superseded
"""


def _vector_text(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.7f}" for v in values) + "]"


def _question_vector(question: str, http: httpx.Client | None) -> str | None:
    """The question as a pgvector literal, or None when embeddings are unavailable."""
    try:
        values = embed([question], "RETRIEVAL_QUERY", http=http, timeout_s=config.EMBED_QUERY_TIMEOUT_S)[0]
    except EmbeddingError as exc:
        log.warning("search_erse: embeddings unavailable (%s); full-text only", exc)
        return None
    return _vector_text(values)


def search_erse(conn: psycopg.Connection, question: str, *, http: httpx.Client | None = None,
                today: date | None = None) -> ErseSearchResult:
    """The best ERSE passages for `question`, fused from full-text and vector search."""
    vector = _question_vector(question, http)
    params = {"question": question, "ignored": QUESTION_WORDS, "vector": vector, "candidates": config.ERSE_CANDIDATES,
              "rrf_k": config.ERSE_RRF_K, "results": config.ERSE_RESULTS}
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(_SEARCH_SQL, params).fetchall()
    latest = conn.execute(_LATEST_WEEK_SQL).fetchone()[0]

    today = today or date.today()
    stale = latest is not None and latest < today - timedelta(days=config.ERSE_STALE_DAYS)
    chunks = [ErseChunk(**{**row, "score": float(row["score"])}) for row in rows]
    return ErseSearchResult(status="ok" if chunks else "no_results", query=question, chunks=chunks,
                            used_vectors=vector is not None, stale=stale, latest_week_end=latest)


def main() -> None:
    """Print what a question retrieves, to judge the search by eye."""
    question = " ".join(sys.argv[1:]) or "quanto do preço do gasóleo são impostos?"
    with psycopg.connect(config.DATABASE_URL, autocommit=True) as conn:
        result = search_erse(conn, question)
    print(f"{question!r}: {result.status}, vectors {'yes' if result.used_vectors else 'NO (full-text only)'}, "
          f"latest week ends {result.latest_week_end}{' (STALE)' if result.stale else ''}\n")
    for c in result.chunks:
        print(f"[{c.chunk_id}] {c.score:.4f}  {c.kind}: {c.heading}\n      {c.text[:200]}...\n")


if __name__ == "__main__":
    main()