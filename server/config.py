"""Settings of the public API (ADR-007). Everything comes from environment variables
(Vercel's project settings in production, .env locally), with safe defaults."""

from __future__ import annotations

import os

from agent import config as _agent_config  # noqa: F401  (loads .env before the variables are read)


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


# "production" on Vercel's production deployment; "preview" on branches; unset locally
ENVIRONMENT = os.getenv("VERCEL_ENV", "local")
IS_PRODUCTION = ENVIRONMENT == "production"

# Who may call the API from a browser: the GitHub Pages site (localhost added via .env)
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "https://pedro-rosado.github.io").split(",")
                if o.strip()]

# Quota protection: questions answered by the models (the answer cache does not count)
IP_DAILY_LIMIT = _int("IP_DAILY_LIMIT", 10)
GLOBAL_DAILY_LIMIT = _int("GLOBAL_DAILY_LIMIT", 80)

# The MCP server's own limits (ADR-008): tool calls, no model behind them
MCP_IP_DAILY_LIMIT = _int("MCP_IP_DAILY_LIMIT", 60)
MCP_GLOBAL_DAILY_LIMIT = _int("MCP_GLOBAL_DAILY_LIMIT", 400)

MAX_MESSAGE_CHARS = 500

# Salt of the IP hash. Required in production: a known salt would let anyone with the
# table test a given IP. Locally a fixed value is fine (the data is the developer's).
_DEV_SALT = "local-development-salt"
IP_HASH_SALT = os.getenv("IP_HASH_SALT", _DEV_SALT)
if IS_PRODUCTION and IP_HASH_SALT == _DEV_SALT:
    raise RuntimeError("IP_HASH_SALT must be set in production")