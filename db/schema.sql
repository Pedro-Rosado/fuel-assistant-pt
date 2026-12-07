-- =============================================================================
-- Schema for the Portuguese fuel-prices assistant (ADR-001).
-- Idempotent: safe to run more than once.
--   psql "$DATABASE_URL" -f db/schema.sql
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;   -- geography points and distance queries
CREATE EXTENSION IF NOT EXISTS pg_trgm;   -- fuzzy search on station names

-- -----------------------------------------------------------------------------
-- fuel: one row per DGEG fuel type. The DGEG code is the primary key.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fuel (
    fuel_id     integer     PRIMARY KEY,           -- DGEG code, e.g. 2101 = Gasóleo simples
    name        text        NOT NULL,              -- DGEG description, kept verbatim
    unit        text        NOT NULL,              -- litre | kg | m3 (prices are not comparable across units)
    family      text        NOT NULL,              -- diesel | petrol | lpg | natural_gas
    is_road     boolean     NOT NULL,              -- false for heating diesel
    updated_at  timestamptz NOT NULL DEFAULT now()
);

-- -----------------------------------------------------------------------------
-- station: SCD type 2. One row per version of a station's attributes.
-- A new version starts when attr_hash changes. A station is closed after
-- CLOSE_AFTER_DAYS consecutive days without appearing in the API.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS station (
    station_version_id bigint  GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    station_id         integer NOT NULL,                        -- DGEG Id (natural key)
    location_type      text    NOT NULL DEFAULT 'fuel_station', -- room for EV chargers later
    source             text    NOT NULL DEFAULT 'dgeg',

    -- Attributes from the daily price listing
    name               text,
    brand              text,
    station_type       text,          -- e.g. Auto-estrada, Outro
    address            text,
    locality           text,
    postal_code        text,
    municipality       text,
    district           text,
    geom               geography(Point, 4326),

    -- Attributes from GetDadosPosto (refreshed on a weekly rotation)
    usage              text,          -- Pública / Privada
    opening_hours      jsonb,         -- {weekdays, saturday, sunday, holiday}
    services           jsonb,         -- sorted list of service names
    payment_methods    jsonb,         -- sorted list of payment methods

    -- Versioning
    attr_hash          text    NOT NULL,
    valid_from         date    NOT NULL,
    valid_to           date,                       -- NULL while the version is current
    is_current         boolean NOT NULL DEFAULT true,

    -- Presence in the API
    first_seen_date    date    NOT NULL,
    last_seen_date     date    NOT NULL,

    CONSTRAINT station_valid_range CHECK (valid_to IS NULL OR valid_to >= valid_from)
);

-- At most one current version per station
CREATE UNIQUE INDEX IF NOT EXISTS station_current_uq ON station (station_id) WHERE is_current;
CREATE INDEX IF NOT EXISTS station_id_idx         ON station (station_id, valid_from);
CREATE INDEX IF NOT EXISTS station_geom_gix       ON station USING gist (geom);
CREATE INDEX IF NOT EXISTS station_name_trgm      ON station USING gin (name gin_trgm_ops);

-- -----------------------------------------------------------------------------
-- price: changes only. A new row starts only when the price changes, at most
-- once per station, fuel and day. The price of day D is the price in force at
-- collection time on D. station_id is the DGEG natural key (no FK, because
-- station is versioned).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS price (
    station_id       integer      NOT NULL,
    fuel_id          integer      NOT NULL REFERENCES fuel (fuel_id),
    price_eur        numeric(6,3) NOT NULL,     -- exact value as published by DGEG
    valid_from       date         NOT NULL,
    valid_to         date,                      -- NULL while the price is open
    dgeg_updated_at  timestamptz  NOT NULL,     -- DGEG "DataAtualizacao" (must be shown to users)
    last_seen_date   date         NOT NULL,     -- last run in which the API returned this price
    PRIMARY KEY (station_id, fuel_id, valid_from),
    CONSTRAINT price_valid_range CHECK (valid_to IS NULL OR valid_to >= valid_from)
);

-- Fast lookup of open prices (the assistant's main query path)
CREATE INDEX IF NOT EXISTS price_open_idx ON price (fuel_id, station_id) WHERE valid_to IS NULL;

-- -----------------------------------------------------------------------------
-- ingestion_run: one row per run. Feeds the quality gate and the
-- "latest successful run" used by the current-price rule.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ingestion_run (
    run_id       bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_date     date        NOT NULL,
    started_at   timestamptz NOT NULL,
    finished_at  timestamptz,
    status       text        NOT NULL,          -- success | failed_gate | failed
    n_prices     integer,
    n_stations   integer,
    n_details    integer,
    message      text
);

CREATE INDEX IF NOT EXISTS ingestion_run_status_idx ON ingestion_run (status, run_date);

-- -----------------------------------------------------------------------------
-- current_price: the only view the assistant should read for "current" prices.
-- A price is current only if the latest successful run saw it.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW current_price AS
WITH last_success AS (
    SELECT max(run_date) AS run_date
    FROM ingestion_run
    WHERE status = 'success'
)
SELECT
    p.station_id,
    p.fuel_id,
    f.name           AS fuel_name,
    f.unit,
    p.price_eur,
    p.dgeg_updated_at,
    s.name           AS station_name,
    s.brand,
    s.municipality,
    s.district,
    s.geom
FROM price AS p
JOIN last_success AS ls ON p.last_seen_date = ls.run_date
JOIN fuel         AS f  ON f.fuel_id = p.fuel_id
JOIN station      AS s  ON s.station_id = p.station_id AND s.is_current
WHERE p.valid_to IS NULL;
