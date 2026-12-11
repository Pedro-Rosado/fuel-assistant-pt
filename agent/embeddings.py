"""Text embeddings with Gemini (ADR-005), over plain HTTP: no SDK in the Vercel bundle.

    embed(["o que é o ISP?"], "RETRIEVAL_QUERY")       -> [[0.01, ...]]  (768 numbers, unit length)
    embed(chunk_texts, "RETRIEVAL_DOCUMENT")            -> one vector per text

Documents and questions use different task types: the model places a question near
the passages that answer it, not near passages that look like the question.

Check the key and the models it can use:  python -m agent.embeddings
"""

from __future__ import annotations

import math
from typing import Literal

import httpx

from agent import config

Task = Literal["RETRIEVAL_QUERY", "RETRIEVAL_DOCUMENT"]


class EmbeddingError(RuntimeError):
    """No vectors: missing key, quota (429), timeout or an unexpected answer."""


def _unit(values: list[float]) -> list[float]:
    """Scale to length 1. Gemini returns unit vectors only at 3072 dimensions; at 768 the
    cosine distance of pgvector needs them normalised to rank like the full model."""
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


def embed(texts: list[str], task: Task, *, http: httpx.Client | None = None,
          timeout_s: float = 30.0) -> list[list[float]]:
    """One unit vector of config.EMBED_DIM numbers per text, in the same order."""
    if not config.GEMINI_API_KEY:
        raise EmbeddingError("GEMINI_API_KEY is not set")
    client = http or httpx.Client()
    url = f"{config.GEMINI_BASE_URL}/models/{config.EMBED_MODEL}:batchEmbedContents"
    vectors: list[list[float]] = []
    for start in range(0, len(texts), config.EMBED_BATCH):
        batch = texts[start:start + config.EMBED_BATCH]
        body = {"requests": [{"model": f"models/{config.EMBED_MODEL}", "content": {"parts": [{"text": t}]},
                              "taskType": task, "outputDimensionality": config.EMBED_DIM} for t in batch]}
        try:
            response = client.post(url, json=body, timeout=timeout_s,
                                   headers={"x-goog-api-key": config.GEMINI_API_KEY})
            response.raise_for_status()
            got = [e["values"] for e in response.json()["embeddings"]]
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise EmbeddingError(f"{type(exc).__name__}: {exc}") from exc
        if len(got) != len(batch) or any(len(v) != config.EMBED_DIM for v in got):
            raise EmbeddingError(f"expected {len(batch)} vectors of {config.EMBED_DIM}, got {len(got)}")
        vectors += [_unit(v) for v in got]
    return vectors


def main() -> None:
    """Check the key: one embedding, and the models this key can call (for ERSE_VISION_MODEL)."""
    vector = embed(["teste"], "RETRIEVAL_QUERY")[0]
    print(f"{config.EMBED_MODEL}: OK ({len(vector)} dimensions)")
    listing = httpx.get(f"{config.GEMINI_BASE_URL}/models", params={"pageSize": 200},
                        headers={"x-goog-api-key": config.GEMINI_API_KEY}, timeout=30)
    listing.raise_for_status()
    names = [m["name"].removeprefix("models/") for m in listing.json().get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    print("Models for generateContent (pick a 'flash' one for ERSE_VISION_MODEL):")
    for name in sorted(n for n in names if "flash" in n):
        print(f"  {name}")


if __name__ == "__main__":
    main()