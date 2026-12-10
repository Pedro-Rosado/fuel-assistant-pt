"""The Vercel deployment files (ADR-007): pure checks, no network, no database.
A mistake here only shows up after a push, as a broken deployment."""

import json
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
EXCLUDED = CONFIG["functions"]["app.py"]["excludeFiles"].strip("{}").split(",")


def test_the_entrypoint_is_the_api():
    from app import app
    from server.main import app as server_app
    assert app is server_app
    assert {r.path for r in app.routes} >= {"/chat", "/health"}


def test_the_function_runs_next_to_the_database_and_within_the_hobby_limits():
    assert CONFIG["regions"] == ["lhr1"]                         # London, like Neon (AWS eu-west-2)
    assert CONFIG["functions"]["app.py"]["maxDuration"] <= 300   # Vercel Hobby maximum


def _excluded(path: str) -> bool:
    return any(fnmatch(path, pattern) for pattern in EXCLUDED)


def test_tests_and_evaluations_are_left_out_but_not_what_the_api_imports():
    assert _excluded("tests/test_server.py") and _excluded("evals/questions.yaml")
    for needed in ("agent/models.yaml", "agent/prompts.py", "server/main.py",
                   "ingestion/config.py", "ingestion/dgeg_client.py"):   # the API imports these
        assert not _excluded(needed), needed


def test_the_python_version_is_pinned():
    assert (ROOT / ".python-version").read_text().strip() in {"3.12", "3.13", "3.14"}   # Vercel's versions



def test_the_page_calls_the_deployed_api_and_only_localhost_otherwise():
    """web/index.html (GitHub Pages) must call the production API; the ?api= override
    is for local development only, so a crafted link cannot redirect what users type."""
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert 'const DEFAULT_API = "https://fuel-assistant-pt.vercel.app";' in page
    assert r"/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/" in page