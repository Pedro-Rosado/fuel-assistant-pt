# ADR-001: Collection and storage of DGEG fuel price data

- Status: accepted
- Date: 2026-12-05

## Context
The assistant needs station data and fuel prices for mainland Portugal. The only
source is the DGEG API (precoscombustiveis.dgeg.gov.pt), which has no history:
it only returns prices updated in the last ~10 days, so stations drop in and out
of the listing (104 left and 43 joined the diesel listing between 30 Nov and 5 Dec).

Probe results (2026-11-30): 14,288 active prices across 3,188 stations and 14
fuel types. Prices change mostly on Mondays (76% that day), and updates happen
throughout the day.

DGEG terms of use: the information is free and may be reused, provided the DGEG
is credited as the source, the date-time of the last price update is shown, and
the information is reproduced faithfully.

Constraints: zero cost, no GPU, a small database.

## Options considered
1. Database: Neon vs Supabase. Neon Free gives 1 GB and 100 CU-hours per project,
   with PostGIS and pgvector. Compute scales to zero after 5 min (cold start).
2. Price storage: daily snapshot (~5.2 M rows, ~0.5 GB/year) vs changes only
   (~0.8 M rows, ~0.1 GB/year; measured 125 bytes per row with indexes). With
   changes only, a missed run loses nothing unless a price changed twice in the gap.
3. Station history: SCD type 1 (overwrite, history lost) vs type 2 (versioned).
4. Location embeddings: rejected. Geography is handled by PostGIS and fuzzy name
   search by pg_trgm; embeddings are reserved for documents (ADR-005).
5. Scheduler: GitHub Actions vs local PC vs Cloud Run. The PC is not always on;
   Cloud Run needs billing setup for no real gain.
6. Raw layer: commit to repo (bloats git) vs Hugging Face dataset vs none.

## Decision
- **Database:** Neon (Postgres + PostGIS + pg_trgm).
- **Scope:** fuel stations only. EV chargers are deferred (no open national API,
  and pricing has no single per-kWh price). `location_type` and `source` columns
  keep the door open.
- **Tables** (`db/schema.sql`):
  - `fuel`: DGEG code (PK), name, unit (litre | kg | m3), family, `is_road`.
  - `station`, SCD type 2:
    - A new version is created when the hash of its attributes changes.
    - Listing attributes are refreshed daily.
    - `GetDadosPosto` attributes (hours, services, payments) are refreshed for
      new stations plus a weekly rotation.
  - `price`, changes only: `valid_from`, `valid_to`, `dgeg_updated_at`,
    `last_seen_date`. It references the DGEG `station_id`, not a station version.
  - `ingestion_run`: one row per run, used by the quality gate.
  - `current_price` (view): the only source of "current" prices.
- **Price grain:** at most one change per station, fuel and day. The price of
  day D is the price in force at collection time on D (~09:00 Lisbon).
- **Closed station or price:** absent from the API for 30 consecutive days.
- **Current price rule:** a price is current only if the latest successful run
  saw it.
- **Freshness:** the database serves history and station data. Questions about
  prices "right now" use a live, cached DGEG tool (detailed in ADR-002).
- **Collection:** GitHub Actions, cron `17 9 * * *` (UTC), plus `workflow_dispatch`.
  - Prices: one request per fuel type.
  - All writes in one transaction.
  - The run log is committed daily, which keeps the schedule alive past the
    60-day inactivity rule.
- **Raw layer:** a daily Parquet file (~340 KB) in a Hugging Face dataset. It is
  created private and made public once the dataset card credits the DGEG.
- **API good practice:**
  - A User-Agent with a contact.
  - Sequential requests at least 1 s apart.
  - Retries only on 5xx and network errors: at most 3, with exponential backoff.
  - Schema validation with Pydantic.
  - Quality gate: abort if fewer than 80% of the last successful run's prices arrive.
  - Idempotent writes.
  - Prices stored exactly as published, with timezone-aware timestamps.

## Consequences
- **Easier:**
  - Years of history fit the free tier.
  - A missed day is mostly recoverable.
  - Station changes are auditable.
  - The history becomes a publishable dataset, and the forecasting base for v2.
- **Harder:**
  - Point-in-time queries need validity-range joins.
  - About 55% of Monday changes land in the history a day late.
  - The first detail fetch of a station creates a short extra version.
- **Obligations:** every answer that shows a price must credit the DGEG and show
  `dgeg_updated_at` (input to ADR-004).
- **Monitor:** run status (GitHub emails on failure), row counts per run,
  database size, and stations flipping in and out of the API.
- **Revisit if:**
  - storage passes 70% of the limit;
  - the DGEG adds a history endpoint or changes its terms;
  - EV chargers enter scope.
