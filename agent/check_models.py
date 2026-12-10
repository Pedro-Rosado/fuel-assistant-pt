"""Check that every model in models.yaml answers (ADR-003). Free catalogs change
often; run this after editing models.yaml or when the agent starts failing.

    python -m agent.check_models              # profile from MODEL_PROFILE (default production)
    python -m agent.check_models local

Each model gets ONE tiny request, so a full check costs one request per entry.
"""

import sys
import time

from agent.errors import describe
from agent.models import load_ladder


def main(profile: str | None = None) -> int:
    failures = 0
    for rung in load_ladder(profile):
        for spec, model in zip(rung.specs, rung.models):
            start = time.monotonic()
            try:
                reply = model.invoke("Responde apenas com a palavra: ok").content
                status = f"OK    {time.monotonic() - start:4.1f}s  {str(reply).strip()[:20]!r}"
            except Exception as exc:  # noqa: BLE001 - report every failure, keep checking the rest
                failures += 1
                status = f"FAIL  {describe(exc, limit=160)}"     # the root cause, not just "Connection error."
            print(f"[{rung.name:6}] {spec.label:55} {status}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))