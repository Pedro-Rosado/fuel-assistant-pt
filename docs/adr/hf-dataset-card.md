---
pretty_name: Portuguese fuel prices (DGEG), raw daily snapshots
language:
  - pt
license: other
license_name: dgeg-reuse-terms
license_link: https://precoscombustiveis.dgeg.gov.pt/
tags:
  - fuel-prices
  - portugal
  - energy
  - tabular
  - time-series
configs:
  - config_name: prices
    default: true
    data_files: "raw/prices/date=*/prices.parquet"
  - config_name: details
    data_files: "raw/details/date=*/details.parquet"
---

# Portuguese fuel prices (DGEG), raw daily snapshots

The raw layer of [fuel-assistant-pt](https://github.com/Pedro-Rosado/fuel-assistant-pt),
an AI assistant for fuel prices in mainland Portugal
([live demo](https://pedro-rosado.github.io/fuel-assistant-pt/)).

Every day at 09:17 UTC a GitHub Actions job calls the public API of the DGEG
(Direção-Geral de Energia e Geologia) price portal and stores **the responses exactly as
published**: every field as text, unparsed and uncorrected. The cleaned and modelled data
(stations with history, prices stored only when they change) lives in the project's
Postgres database; this dataset keeps the originals, so any table can be rebuilt and any
cleaning step can be checked against the source.

## Source and terms of reuse

- **Fuel prices and stations:** [DGEG, Direção-Geral de Energia e Geologia](https://precoscombustiveis.dgeg.gov.pt/).
  Prices are reported by the stations themselves.
- DGEG allows free reuse of this information provided that **the DGEG is credited as
  the source**, **the date and time of the last price update is shown** (field
  `DataAtualizacao`) and **the information is reproduced faithfully**. This dataset
  keeps every value as published to respect that; if you reuse it, the same three
  conditions apply to you.
- This is a personal portfolio project, not affiliated with the DGEG, the ERSE or any
  fuel company. Check the source before relying on a price: stations can change prices
  at any time.

## Layout

```
raw/prices/date=YYYY-MM-DD/prices.parquet      one row per station x fuel, that day
raw/details/date=YYYY-MM-DD/details.parquet    one row per station detail call, that day
raw/erse/<kind>/<sha256[:12]>-<file name>.pdf  ERSE documents as downloaded (see below)
```

Files are Parquet with zstd compression, partitioned by the collection date (Lisbon).

### `prices` (default configuration)

One row per station and fuel, from the endpoint `PesquisarPostos` (one request per fuel).
All DGEG fields are kept as text, under their original Portuguese names; the main ones:

| Column | Meaning |
|---|---|
| `fuel_id` | DGEG fuel id of the request (see the table below) |
| `fetched_at` | when the project collected the row (ISO 8601) |
| `Id` | DGEG station id |
| `Nome`, `Marca`, `TipoPosto` | station name, brand, station type |
| `Morada`, `Localidade`, `CodPostal`, `Municipio`, `Distrito` | address |
| `Latitude`, `Longitude` | position (WGS 84) |
| `Preco` | price as published, e.g. `"1,849 €"` (decimal comma, euro sign) |
| `DataAtualizacao` | last price update, Lisbon local time, `YYYY-MM-DD HH:MM` |

Other fields returned by the API are kept too; their set can change if the DGEG changes
its API.

Main fuel ids:

| `fuel_id` | Fuel |
|---|---|
| 2101 | Gasóleo simples |
| 2105 | Gasóleo especial |
| 2115 | Biodiesel B15 |
| 3201 | Gasolina simples 95 |
| 3205 | Gasolina especial 95 |
| 3400 | Gasolina 98 |
| 3405 | Gasolina especial 98 |
| 3210 | Gasolina de mistura (motores a 2 tempos) |
| 1120 | GPL Auto |
| 1141 | GNC (€/m³) |
| 1143 | GNC (€/kg) |
| 1142 | GNL (€/kg) |

### `details`

One row per station detail request (endpoint `GetDadosPosto`): `station_id`,
`fetched_at` and `payload_json`, the full response as a JSON string (opening hours,
services, payment methods and the other fields the price listing does not have).

### ERSE documents (`raw/erse/`)

The PDFs the assistant uses to answer questions on taxes and price formation, kept
exactly as downloaded from the [ERSE, Entidade Reguladora dos Serviços Energéticos](https://www.erse.pt/)
website, so every passage in the database can be traced back to its file:

- `weekly_report/`: the weekly price-supervision report, one per week;
- `explainer/`: ERSExplica "20 Perguntas & 20 Respostas" on price formation.

The file name starts with the first 12 characters of the file's SHA-256. These are
ERSE publications made public on its website; the ERSE is their author and source.

## How to use

```python
from datasets import load_dataset

prices = load_dataset("pmrosado/AI-FUEL-PROJECT", "prices", split="train")
```

Or a single day with Polars:

```python
import polars as pl

day = pl.read_parquet(
    "hf://datasets/pmrosado/AI-FUEL-PROJECT/raw/prices/date=2026-12-11/prices.parquet")
# Preco is text: "1,849 €" -> 1.849
day = day.with_columns(
    pl.col("Preco").str.replace("€", "").str.strip_chars().str.replace(",", ".")
      .cast(pl.Float64).alias("price_eur"))
```

## Collection

- Scheduled job: GitHub Actions, daily at 09:17 UTC, plus manual runs.
- One request per fuel for prices; requests at least 1 second apart, with a
  User-Agent that identifies the project.
- Quality gate: a run that returns fewer than 80% of the previous run's prices is
  aborted and nothing is written.
- Coverage: mainland Portugal only (the DGEG portal does not cover Madeira or the
  Azores, where prices are set by the regional governments).
- History starts on the first day of collection; missing days mean the job failed or
  the API was down that day.

## Limitations

- These are the prices the stations reported to the DGEG at collection time; a price
  may have changed since, and errors in the source are kept as they are.
- One snapshot per day: changes within a day are not captured here (the assistant reads
  live prices for its answers).
- Field names and formats follow the DGEG API and may change without notice.

## Citation

If you use this dataset, credit the DGEG as the source of the prices, and optionally
this project:

```
Rosado, P. (2026). Portuguese fuel prices (DGEG), raw daily snapshots.
Hugging Face. https://huggingface.co/datasets/pmrosado/AI-FUEL-PROJECT
```