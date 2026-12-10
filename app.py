"""Vercel entrypoint (ADR-007): Vercel looks for a top-level `app` in app.py.

The application lives in server/main.py; this file only exposes it under the name
and place Vercel detects, so `uvicorn server.main:app` and Vercel run the same app.
"""

from server.main import app  # noqa: F401