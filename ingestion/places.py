"""Gazetteer refresh (ADR-002): municipalities from DGEG + places derived from stations.

Runs inside the daily ingestion transaction, after stations are updated, so the
gazetteer always matches the current stations. Rebuilding ~2.6k rows takes well
under a second, so a full rebuild is simpler than incremental updates.
"""

from __future__ import annotations

from typing import Any

import psycopg

# Each statement rebuilds one place_type from the current station versions.
# Stations without coordinates or without the grouping field are skipped.
_PLACE_SQL = {
    "municipality": """
        INSERT INTO place (place_type, name, name_norm, municipality, municipality_id,
                           district, geom, n_stations)
        SELECT 'municipality',
               m.name,
               lower(unaccent(m.name)),
               m.name,
               m.municipality_id,
               m.district,
               ST_Centroid(ST_Collect(s.geom::geometry))::geography,
               count(*)
        FROM station AS s
        JOIN municipality AS m
          ON lower(unaccent(m.name)) = lower(unaccent(s.municipality))
         AND lower(unaccent(m.district)) = lower(unaccent(s.district))
        WHERE s.is_current
          AND s.geom IS NOT NULL
        GROUP BY m.name, m.municipality_id, m.district
    """,
    "locality": """
        INSERT INTO place (place_type, name, name_norm, municipality, municipality_id,
                           district, geom, n_stations)
        SELECT 'locality',
               mode() WITHIN GROUP (ORDER BY trim(s.locality)),   -- most common spelling
               lower(unaccent(trim(s.locality))),
               s.municipality,
               m.municipality_id,
               s.district,
               ST_Centroid(ST_Collect(s.geom::geometry))::geography,
               count(*)
        FROM station AS s
        LEFT JOIN municipality AS m
               ON lower(unaccent(m.name)) = lower(unaccent(s.municipality))
              AND lower(unaccent(m.district)) = lower(unaccent(s.district))
        WHERE s.is_current
          AND s.geom IS NOT NULL
          AND coalesce(trim(s.locality), '') <> ''
        GROUP BY lower(unaccent(trim(s.locality))), s.municipality, m.municipality_id, s.district
    """,
    "postal_code": """
        INSERT INTO place (place_type, name, name_norm, municipality, municipality_id,
                           district, geom, n_stations)
        SELECT 'postal_code',
               left(s.postal_code, 4),
               left(s.postal_code, 4),
               s.municipality,
               m.municipality_id,
               s.district,
               ST_Centroid(ST_Collect(s.geom::geometry))::geography,
               count(*)
        FROM station AS s
        LEFT JOIN municipality AS m
               ON lower(unaccent(m.name)) = lower(unaccent(s.municipality))
              AND lower(unaccent(m.district)) = lower(unaccent(s.district))
        WHERE s.is_current
          AND s.geom IS NOT NULL
          AND s.postal_code ~ '^[0-9]{4}'
        GROUP BY left(s.postal_code, 4), s.municipality, m.municipality_id, s.district
    """,
}


def upsert_municipalities(conn: psycopg.Connection, raw: list[dict[str, Any]]) -> None:
    """Upsert the official DGEG municipality list (GetMunicipios)."""
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO municipality (municipality_id, name, district_id, district)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (municipality_id) DO UPDATE
            SET name = EXCLUDED.name,
                district_id = EXCLUDED.district_id,
                district = EXCLUDED.district,
                refreshed_at = now()
            """,
            [(m["Id"], m["Descritivo"], m["IdDistrito"], m["Distrito"]["Descritivo"]) for m in raw],
        )


def rebuild_places(conn: psycopg.Connection) -> dict[str, int]:
    """Replace the whole gazetteer with places derived from current stations."""
    counts: dict[str, int] = {}
    with conn.cursor() as cur:
        cur.execute("DELETE FROM place")
        for place_type, sql in _PLACE_SQL.items():
            cur.execute(sql)
            counts[place_type] = cur.rowcount
    return counts