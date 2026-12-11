"""Raw layer: today's untouched API payloads as Parquet in a Hugging Face dataset.

Layout in the dataset repo:
    raw/prices/date=YYYY-MM-DD/prices.parquet     one row per station x fuel
    raw/details/date=YYYY-MM-DD/details.parquet   one row per detail call
    raw/erse/<kind>/<sha256[:12]>-<file name>.pdf  ERSE documents as downloaded (ADR-005)

Values are kept exactly as DGEG published them (reuse terms ask for a faithful
reproduction, the DGEG as source and the last-update timestamp).
"""

from __future__ import annotations

import json
import logging
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any

import polars as pl
from huggingface_hub import HfApi

from ingestion import config

log = logging.getLogger(__name__)


def _prices_frame(raw_by_fuel: dict[int, list[dict[str, Any]]], fetched_at: datetime) -> pl.DataFrame:
    """Flatten raw listing rows; every DGEG field is kept as text, unparsed."""
    records = [
        {"fuel_id": fuel_id, "fetched_at": fetched_at.isoformat(),
         **{key: None if value is None else str(value) for key, value in row.items()}}
        for fuel_id, rows in raw_by_fuel.items()
        for row in rows
    ]
    return pl.DataFrame(records, infer_schema_length=None)


def _details_frame(raw_details: dict[int, dict[str, Any]], fetched_at: datetime) -> pl.DataFrame:
    """One row per station, full payload kept as a JSON string."""
    return pl.DataFrame(
        [{"station_id": station_id, "fetched_at": fetched_at.isoformat(),
          "payload_json": json.dumps(payload, ensure_ascii=False)}
         for station_id, payload in raw_details.items()],
        schema={"station_id": pl.Int64, "fetched_at": pl.Utf8, "payload_json": pl.Utf8},
    )


def upload_raw(run_day: date, fetched_at: datetime,
               raw_by_fuel: dict[int, list[dict[str, Any]]],
               raw_details: dict[int, dict[str, Any]]) -> bool:
    """Write both Parquet files and upload them in one commit. Returns False if not configured."""
    if not (config.HF_REPO_ID and config.HF_TOKEN):
        log.info("HF_REPO_ID/HF_TOKEN not set; skipping raw layer upload")
        return False

    api = HfApi(token=config.HF_TOKEN)
    # Created private; make it public once the dataset card credits the DGEG.
    api.create_repo(config.HF_REPO_ID, repo_type="dataset", private=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        prices_path = root / "raw" / "prices" / f"date={run_day}" / "prices.parquet"
        details_path = root / "raw" / "details" / f"date={run_day}" / "details.parquet"
        prices_path.parent.mkdir(parents=True)
        details_path.parent.mkdir(parents=True)
        _prices_frame(raw_by_fuel, fetched_at).write_parquet(prices_path, compression="zstd")
        _details_frame(raw_details, fetched_at).write_parquet(details_path, compression="zstd")

        api.upload_folder(
            repo_id=config.HF_REPO_ID,
            repo_type="dataset",
            folder_path=tmp,
            commit_message=f"Raw DGEG snapshot {run_day}",
        )
    return True


def upload_document(kind: str, file_name: str, sha256: str, data: bytes) -> bool:
    """Keep an ERSE PDF as downloaded, so every chunk can be rebuilt from it (ADR-005)."""
    if not (config.HF_REPO_ID and config.HF_TOKEN):
        log.info("HF_REPO_ID/HF_TOKEN not set; skipping the ERSE PDF upload")
        return False
    api = HfApi(token=config.HF_TOKEN)
    api.create_repo(config.HF_REPO_ID, repo_type="dataset", private=True, exist_ok=True)
    api.upload_file(path_or_fileobj=data, path_in_repo=f"raw/erse/{kind}/{sha256[:12]}-{file_name}",
                    repo_id=config.HF_REPO_ID, repo_type="dataset",
                    commit_message=f"Raw ERSE {kind}: {file_name}")
    return True