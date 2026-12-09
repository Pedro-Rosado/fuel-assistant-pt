"""Polite client for the DGEG fuel-price API, with typed, validated responses.

Good-practice rules from ADR-001:
  * identifies itself with a User-Agent that has a contact,
  * sends requests one at a time, at least REQUEST_PAUSE_S apart,
  * retries only on 5xx and network errors (max MAX_RETRIES, exponential backoff),
  * stops at once on 4xx, because that means a bug on our side,
  * validates every payload with Pydantic before anything is written.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ingestion import config

log = logging.getLogger(__name__)


class DgegError(RuntimeError):
    """The API failed or answered something we cannot trust."""


# -----------------------------------------------------------------------------
# Response models. Field aliases are the DGEG names; attributes are snake_case.
# -----------------------------------------------------------------------------
class FuelType(BaseModel):
    model_config = ConfigDict(extra="ignore")

    fuel_id: int = Field(alias="Id")
    name: str = Field(alias="Descritivo")
    unit_raw: str = Field(alias="UnidadeMedida")
    is_road: bool = Field(alias="fl_rodoviario")
    is_active: bool = Field(alias="fl_ativo")

    @property
    def unit(self) -> str:
        """Normalised unit: litre | kg | m3."""
        return {"litro": "litre"}.get(self.unit_raw.lower(), self.unit_raw.lower())

    @property
    def family(self) -> str:
        """Coarse family, used later to map 'gasóleo' or 'gasolina' to codes."""
        name = self.name.lower()
        if name.startswith(("gasóleo", "biodiesel")):
            return "diesel"
        if name.startswith("gasolina"):
            return "petrol"
        if name.startswith("gpl"):
            return "lpg"
        if name.startswith(("gnc", "gnl")):
            return "natural_gas"
        return "other"


class PriceRow(BaseModel):
    """One station x fuel row from PesquisarPostos."""

    model_config = ConfigDict(extra="ignore")

    station_id: int = Field(alias="Id")
    name: str | None = Field(default=None, alias="Nome")
    brand: str | None = Field(default=None, alias="Marca")
    station_type: str | None = Field(default=None, alias="TipoPosto")
    address: str | None = Field(default=None, alias="Morada")
    locality: str | None = Field(default=None, alias="Localidade")
    postal_code: str | None = Field(default=None, alias="CodPostal")
    municipality: str | None = Field(default=None, alias="Municipio")
    district: str | None = Field(default=None, alias="Distrito")
    latitude: float | None = Field(default=None, alias="Latitude")
    longitude: float | None = Field(default=None, alias="Longitude")
    price_eur: Decimal = Field(alias="Preco")
    dgeg_updated_at: datetime = Field(alias="DataAtualizacao")

    @field_validator("price_eur", mode="before")
    @classmethod
    def parse_price(cls, value: Any) -> Decimal:
        """'1,849 €' -> Decimal('1.849'). Kept exact (DGEG asks for faithful reuse)."""
        text = str(value).replace("€", "").replace("\xa0", "").strip().replace(",", ".")
        price = Decimal(text)
        if not Decimal("0.1") <= price <= Decimal("10"):
            raise ValueError(f"price out of plausible range: {value!r}")
        return price

    @field_validator("dgeg_updated_at", mode="before")
    @classmethod
    def parse_timestamp(cls, value: Any) -> datetime:
        """'2026-12-01 15:30' is Lisbon local time; store it timezone-aware."""
        naive = datetime.strptime(str(value), "%Y-%m-%d %H:%M")
        return naive.replace(tzinfo=config.LOCAL_TZ)


class StationDetail(BaseModel):
    """Flattened subset of GetDadosPosto that is not in the price listing."""

    usage: str | None
    opening_hours: dict[str, str | None] | None
    services: list[str]
    payment_methods: list[str]

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "StationDetail":
        hours = payload.get("HorarioPosto") or None
        return cls(
            usage=payload.get("Utilizacao"),
            opening_hours=None if hours is None else {
                "weekdays": hours.get("DiasUteis"),
                "saturday": hours.get("Sabado"),
                "sunday": hours.get("Domingo"),
                "holiday": hours.get("Feriado"),
            },
            # Sorted so that a re-ordering by the API does not create a new version
            services=sorted(s["Descritivo"] for s in payload.get("Servicos") or []),
            payment_methods=sorted(m["Descritivo"] for m in payload.get("MeiosPagamento") or []),
        )


# -----------------------------------------------------------------------------
# Client
# -----------------------------------------------------------------------------
class DgegClient:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        # `transport` lets tests replace the network with an httpx.MockTransport.
        self._http = httpx.Client(
            base_url=config.BASE_URL,
            headers={"User-Agent": config.USER_AGENT, "Accept": "application/json"},
            timeout=config.REQUEST_TIMEOUT_S,
            transport=transport,
        )
        self._last_request_at = 0.0
        self.n_requests = 0

    def close(self) -> None:
        self._http.close()

    def _wait_turn(self) -> None:
        """Keep at least REQUEST_PAUSE_S between two requests."""
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < config.REQUEST_PAUSE_S:
            time.sleep(config.REQUEST_PAUSE_S - elapsed)
        self._last_request_at = time.monotonic()

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """GET with retries on 5xx/network errors only. Returns 'resultado'."""
        last_error: Exception | None = None
        for attempt in range(1, config.MAX_RETRIES + 1):
            self._wait_turn()
            self.n_requests += 1
            try:
                response = self._http.get(path, params=params)
            except httpx.TransportError as exc:          # timeout, DNS, reset...
                last_error = exc
            else:
                if response.status_code < 400:
                    payload = response.json()
                    if not payload.get("status"):
                        raise DgegError(f"{path}: API status false ({payload.get('mensagem')})")
                    return payload["resultado"]
                if response.status_code < 500:           # 4xx: our bug, do not retry
                    raise DgegError(f"{path}: HTTP {response.status_code} {response.text[:200]}")
                last_error = DgegError(f"{path}: HTTP {response.status_code}")

            if attempt < config.MAX_RETRIES:
                backoff = 2 ** attempt                    # 2 s, 4 s
                log.warning("Attempt %s failed for %s (%s); retrying in %ss",
                            attempt, path, last_error, backoff)
                time.sleep(backoff)
        raise DgegError(f"{path}: failed after {config.MAX_RETRIES} attempts") from last_error

    # --- Endpoints -------------------------------------------------------------
    def fuel_types(self) -> list[FuelType]:
        return [FuelType.model_validate(item) for item in self._get("/GetTiposCombustiveis")]

    def prices_for_fuel(self, fuel_id: int, municipality_ids: list[int] | None = None,
                        ) -> tuple[list[PriceRow], list[dict[str, Any]]]:
        """Prices for one fuel, nationwide or limited to some municipalities.

        Returns (validated rows, raw payload for the raw layer).
        """
        params: dict[str, Any] = {"idsTiposComb": fuel_id, "qtdPorPagina": config.PAGE_SIZE, "pagina": 1}
        if municipality_ids:
            params["idsMunicipios"] = ",".join(str(m) for m in municipality_ids)
        raw = self._get("/PesquisarPostos", params) or []
        expected = raw[0]["Quantidade"] if raw else 0
        if len(raw) < expected:
            raise DgegError(f"fuel {fuel_id}: got {len(raw)} rows, API reports {expected}; "
                            "PAGE_SIZE is too small")
        return [PriceRow.model_validate(item) for item in raw], raw

    def municipalities(self) -> list[dict[str, Any]]:
        """Official mainland municipality list with DGEG ids (one request)."""
        raw = self._get("/GetMunicipios")
        if len(raw) < 250:                      # 278 expected; a short list is suspicious
            raise DgegError(f"GetMunicipios returned only {len(raw)} municipalities")
        return raw

    def station_detail(self, station_id: int) -> tuple[StationDetail, dict[str, Any]]:
        raw = self._get("/GetDadosPosto", {"id": station_id})
        return StationDetail.from_payload(raw), raw