"""Settings for the ingestion job. Secrets come from environment variables."""

import os
from datetime import date, datetime
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

# Load a local .env when present. In GitHub Actions there is none, so the
# repository secrets (real environment variables) are used instead.
load_dotenv()

# --- DGEG API ----------------------------------------------------------------
BASE_URL = "https://precoscombustiveis.dgeg.gov.pt/api/PrecoComb"
USER_AGENT = os.getenv(
    "DGEG_USER_AGENT",
    "fuel-assistant-pt/0.1 (+https://github.com/Pedro-Rosado/fuel-assistant-pt)",
)
REQUEST_PAUSE_S = 1.0      # minimum gap between two requests
REQUEST_TIMEOUT_S = 30.0
MAX_RETRIES = 3            # only for 5xx and network errors
PAGE_SIZE = 5000           # one page holds every station for a fuel type

# --- Business rules (ADR-001) ------------------------------------------------
LOCAL_TZ = ZoneInfo("Europe/Lisbon")
CLOSE_AFTER_DAYS = 30      # closed = absent from the API for 30 consecutive days
DETAIL_ROTATION_DAYS = 7   # every station's details are refreshed once a week
MIN_ROWS_RATIO = 0.8       # quality gate versus the last successful run
MAX_DETAIL_CALLS = int(os.getenv("MAX_DETAIL_CALLS", "5000"))

# --- Destinations ------------------------------------------------------------
DATABASE_URL = os.getenv("DATABASE_URL")
HF_REPO_ID = os.getenv("HF_REPO_ID")   # e.g. "Pedro-Rosado/pt-fuel-prices"
HF_TOKEN = os.getenv("HF_TOKEN")
LOG_PATH = os.getenv("RUN_LOG_PATH", "logs/last_run.json")


def run_date() -> date:
    """Run date in Lisbon time. RUN_DATE=YYYY-MM-DD overrides it (tests only)."""
    override = os.getenv("RUN_DATE")
    if override:
        return date.fromisoformat(override)
    return datetime.now(LOCAL_TZ).date()
