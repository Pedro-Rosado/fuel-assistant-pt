# ADR-002: Location resolution, distance, "is it worth it?" and live prices

- Status: accepted
- Date: 2026-12-09

## Context
Most questions are about places ("near NorteShopping", "on the way to Braga")
and about prices "right now". The database (ADR-001) holds station coordinates
and daily prices, but:
- users name places, not coordinates;
- the daily snapshot misses intraday changes, notably on Mondays.

Free services have hard limits:
- Nominatim (public): at most 1 request/s for the whole application, a custom
  User-Agent, OSM attribution, results cached; no autocomplete or bulk geocoding.
- OpenRouteService (free plan): 2,000 directions/day (40/min) and 500 matrix/day
  (40/min). The base URL is now api.heigit.org (api.openrouteservice.org is deprecated).
- DGEG `PesquisarPostos` accepts `idDistrito` and `idsMunicipios` filters, so a
  live query can be limited to one municipality.

## Options considered
1. Geocoding: Nominatim only vs a local gazetteer only vs layered (local first,
   Nominatim as fallback).
2. Distance: straight line only vs road distance for everything vs straight line
   to filter and road distance where it matters.
3. Routes: sample points along the road vs one directions call plus a PostGIS
   buffer around the route geometry.
4. "Worth it": fuel cost only vs fuel plus time cost.
5. Current prices: database only vs live DGEG on every question vs live DGEG
   with a short cache.

## Decision
1. **Geocoding, in this order:**
   1. Location shared by the browser or Telegram ("near me").
   2. Local gazetteer in Postgres (municipalities from `GetMunicipios`, plus the
      localities and postal codes of stations), matched with `pg_trgm`.
   3. Nominatim for points of interest and addresses, with `countrycodes=pt`.
      Every result is cached in `geocode_cache`, so a place is never requested twice.
   4. Several plausible candidates: the tool returns `ambiguous` with the list,
      and the agent asks for clarification (ADR-004).
2. **Distance:**
   - Straight line (PostGIS `ST_DWithin`) selects up to 20 candidates within the radius.
   - Road distance and time (OpenRouteService matrix) is used only for "is it
     worth it?" and for routes.
   - Every answer states which distance it used.
3. **Routes:**
   1. One OpenRouteService directions call returns the route geometry.
   2. PostGIS selects the stations within 2 km of the route.
   3. The detour of each candidate is d(A→station) + d(station→B) − d(A→B),
      from one matrix call.
4. **"Is it worth it?":**
   - savings = litres × (reference price − candidate price)
   - fuel cost = extra km × consumption / 100 × candidate price
   - time cost = extra minutes / 60 × value of time
   - net = savings − fuel cost − time cost; worth it when net > 0.

   The reference is the **nearest station** (no detour), not the zone average.
   Extra km and minutes are measured against the round trip to the reference
   station, using road values from OpenRouteService.

   Defaults are 40 litres, 6.5 l/100 km and 10 €/h for the value of time. They
   are configurable, always stated in the answer, and replaced by the user's
   values when given.
5. **Live prices:**
   - A tool queries DGEG with the municipality filter.
   - Responses are cached for 30 minutes per (fuel, municipality).
   - Coordinates and station details come from the database; only prices come live.
   - When the live price differs from the database, the live price wins, and its
     DGEG update time is shown.
   - The cache is in-process for now; revisit it in ADR-007 if there are several workers.

## Consequences
- **Easier:**
  - Most place names resolve with no external call.
  - The OpenRouteService quota is spent only where road distance changes the answer.
  - Prices shown are as fresh as DGEG itself.
- **Harder:**
  - Two new tables (`place`, `geocode_cache`) and a gazetteer refresh job.
  - Answers mix straight-line and road distances, so labelling is mandatory.
- **Obligations:**
  - OSM attribution wherever Nominatim or map data is shown.
  - The same polite API rules as ADR-001 for Nominatim, OpenRouteService and the live DGEG calls.
- **Monitor:** Nominatim and OpenRouteService calls per day, cache hit rate, and
  how often the live price differs from the database.
- **Revisit if:**
  - the OpenRouteService quota exceeds 50% on a typical day;
  - Nominatim blocks us;
  - users routinely override the defaults (they would then be wrong).