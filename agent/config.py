"""Settings for the agent's tools. Secrets come from environment variables (.env locally)."""

import os

from dotenv import load_dotenv

load_dotenv()   # must run before any os.getenv below

DATABASE_URL = os.getenv("DATABASE_URL")

# --- Nominatim (public OSM server: 1 request/s for the whole app, cache everything)
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_USER_AGENT = os.getenv(
    "NOMINATIM_USER_AGENT",
    "fuel-assistant-pt/0.1 (+https://github.com/Pedro-Rosado/fuel-assistant-pt)",
)
NOMINATIM_MIN_INTERVAL_S = 1.1   # a little above the 1 request/s limit
OSM_ATTRIBUTION = "© OpenStreetMap contributors"

# --- Coverage: DGEG data is mainland Portugal only (lat/lon bounding box)
MAINLAND_BBOX = {"lat_min": 36.9, "lat_max": 42.2, "lon_min": -9.6, "lon_max": -6.1}

# --- Ambiguity rules (ADR-002)
SAME_PLACE_KM = 10.0        # candidates closer than this are treated as one place
MIN_STATION_SHARE = 0.2     # gazetteer candidates below 20% of the best one are noise
FUZZY_MIN_SIMILARITY = 0.5    # pg_trgm similarity to offer a "did you mean ...?" candidate
FUZZY_FOUND_SIMILARITY = 0.75 # at or above this, a fuzzy match is accepted without asking
MAX_CANDIDATES = 5          # options offered when asking the user to clarify

# --- Live DGEG prices (ADR-002)
LIVE_CACHE_TTL_S = 30 * 60  # a price read from DGEG is reused for 30 minutes

# --- cheapest_nearby (ADR-002)
DEFAULT_RADIUS_KM = 5.0
MAX_RADIUS_KM = 50.0
DEFAULT_RESULTS = 5

# --- OpenRouteService (free plan: 2,000 directions/day, 500 matrix/day; ADR-002)
ORS_API_KEY = os.getenv("ORS_API_KEY")
ORS_BASE_URL = "https://api.heigit.org/openrouteservice/v2"   # api.openrouteservice.org is deprecated
ORS_ATTRIBUTION = "© openrouteservice.org by HeiGIT | Map data © OpenStreetMap contributors"

# --- worth_it defaults (ADR-002): always stated in the answer, replaced by the user's values
DEFAULT_LITRES = 40.0
DEFAULT_CONSUMPTION_L_100KM = 6.5

# --- cheapest_on_route (ADR-002)
ROUTE_CORRIDOR_KM = 2.0     # stations at most this far (straight line) from the route

# --- find_station (ADR-002, step 7): score = word_similarity + 0.5 x similarity
STATION_FOUND_SCORE = 0.7     # best match accepted when at least this good...
STATION_FOUND_GAP = 0.1       # ...and this far ahead of the second one
STATION_MIN_SCORE = 0.5       # below this, nothing is offered
STATION_NEAR_RADIUS_KM = 25.0  # when a location is known, search only around it
STATION_NUMBER_BONUS = 0.3     # "Matosinhos 2": the station with that number wins (trigrams ignore "2")

# --- Conversation memory (ADR-003)
MEMORY_TURNS = 3                 # previous question/answer pairs sent to the model
MEMORY_PLACES = 5                # places resolved in this conversation, reused without asking again
CONVERSATION_TTL_S = 60 * 60     # a conversation idle for 1 hour starts fresh
MAX_CONVERSATION_ID_LEN = 64

# --- Answer cache (ADR-003): the same first question gets the same answer, no model call
ANSWER_CACHE_TTL_S = 30 * 60     # = LIVE_CACHE_TTL_S: a cached answer is never older than its prices
ANSWER_CACHE_LOCATION_DECIMALS = 3   # shared location rounded to ~100 m in the key

# --- Gemini API (ADR-005): embeddings for the ERSE documents, free tier, no card
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
EMBED_MODEL = "gemini-embedding-001"
EMBED_DIM = 768                  # smaller than the default 3072: same quality ranking, 4x less storage
EMBED_QUERY_TIMEOUT_S = 3.0      # a user is waiting: past this, search falls back to full-text
EMBED_BATCH = 100                # texts per batchEmbedContents request

# --- search_erse (ADR-005)
ERSE_CANDIDATES = 20             # per search method, before fusion
ERSE_RESULTS = 5                 # passages sent to the model
ERSE_PASSAGE_CHARS = 1200        # each passage is cut near this length for the model (tokens per minute)
ERSE_RRF_K = 60                  # Reciprocal Rank Fusion constant (the usual value)
ERSE_STALE_DAYS = 14             # a weekly report older than this is flagged in the answer