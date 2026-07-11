from __future__ import annotations

import os
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime, timedelta, time as dt_time
from zoneinfo import ZoneInfo

import httpx

from app.models.price_profile import PricePoint, PriceProfile

ENERGY_CHARTS_API = "https://api.energy-charts.info/price"
ENTSOE_API = "https://web-api.tp.entsoe.eu/api"
HU_BIDDING_ZONE = "10Y1001A1001A82H"


def _localname(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _parse_a44_points(xml_text: str) -> list[tuple[int, float]]:
    """Return (position, price_eur_per_mwh) pairs from ENTSO-E A44 XML."""
    root = ET.fromstring(xml_text)
    points: list[tuple[int, float]] = []
    for element in root.iter():
        if _localname(element.tag) != "Point":
            continue
        values = {_localname(child.tag): child.text for child in element}
        try:
            points.append((int(values["position"] or ""), float(values["price.amount"] or "")))
        except (KeyError, ValueError):
            continue
    return sorted(points)


def _budapest_day_window_utc(day: date) -> tuple[str, str]:
    budapest = ZoneInfo("Europe/Budapest")
    start = datetime.combine(day, dt_time.min, tzinfo=budapest).astimezone(ZoneInfo("UTC"))
    end = (datetime.combine(day, dt_time.min, tzinfo=budapest) + timedelta(days=1)).astimezone(
        ZoneInfo("UTC")
    )
    return start.strftime("%Y%m%d%H%M"), end.strftime("%Y%m%d%H%M")


def _eur_mwh_to_huf_kwh(price: float, eur_huf_rate: float) -> float:
    return price * eur_huf_rate / 1000.0


def _parse_energy_charts_profile(
    payload: dict[str, object], day: date, eur_huf_rate: float
) -> PriceProfile:
    """Average quarter-hours by Budapest hour and convert EUR/MWh to HUF/kWh."""
    timestamps = payload.get("unix_seconds")
    prices = payload.get("price")
    if not isinstance(timestamps, list) or not isinstance(prices, list):
        raise RuntimeError("Energy-Charts válaszból hiányzik az időbélyeg vagy az ár")
    if len(timestamps) != len(prices) or not timestamps:
        raise RuntimeError("Energy-Charts időbélyeg/ár elemszám eltérés")

    budapest = ZoneInfo("Europe/Budapest")
    utc = ZoneInfo("UTC")
    by_hour: dict[int, list[float]] = {}
    for timestamp, price in zip(timestamps, prices, strict=True):
        try:
            local_time = datetime.fromtimestamp(float(timestamp), tz=utc).astimezone(budapest)
            numeric_price = float(price)
        except (TypeError, ValueError, OSError) as exc:
            raise RuntimeError("Érvénytelen Energy-Charts árpont") from exc
        if local_time.date() == day:
            by_hour.setdefault(local_time.hour, []).append(numeric_price)

    missing = [hour for hour in range(24) if hour not in by_hour]
    if missing:
        raise RuntimeError(f"Hiányos Energy-Charts napi profil, hiányzó órák: {missing}")
    return PriceProfile(
        points=[
            PricePoint(
                hour=hour,
                price=round(
                    _eur_mwh_to_huf_kwh(sum(by_hour[hour]) / len(by_hour[hour]), eur_huf_rate), 4
                ),
            )
            for hour in range(24)
        ]
    )


@dataclass
class SpotMonitorSnapshot:
    configured: bool
    source: str
    last_fetch_epoch: float | None
    cache_age_seconds: float | None
    ttl_seconds: float
    cached_hit: bool
    last_error: str | None = None
    price_day: date | None = None


class SpotPriceMonitorService:
    """Token-free Energy-Charts HU prices, with optional ENTSO-E fallback."""

    def __init__(self, ttl_seconds: float = 3600.0) -> None:
        self._ttl = ttl_seconds
        self._token = os.environ.get("ENTSOE_SECURITY_TOKEN", "").strip()
        try:
            self._eur_huf_rate = float(os.environ.get("EUR_HUF_RATE", "400"))
        except ValueError as exc:
            raise ValueError("EUR_HUF_RATE szám kell legyen") from exc
        if self._eur_huf_rate <= 0:
            raise ValueError("EUR_HUF_RATE pozitív kell legyen")
        self._cache_profile: PriceProfile | None = None
        self._cache_day: date | None = None
        self._cache_mono = 0.0
        self._last_error: str | None = None
        self._last_fetch_mono: float | None = None
        self._source = "Energy-Charts HU"

    def configured(self) -> bool:
        return True

    @property
    def cache_ttl_seconds(self) -> float:
        return self._ttl

    def snapshot(self) -> SpotMonitorSnapshot:
        now = time.monotonic()
        age = now - self._cache_mono if self._cache_mono else None
        return SpotMonitorSnapshot(
            configured=True,
            source=self._source,
            last_fetch_epoch=self._last_fetch_mono,
            cache_age_seconds=age,
            ttl_seconds=self._ttl,
            cached_hit=self._cache_profile is not None and age is not None and age < self._ttl,
            last_error=self._last_error,
            price_day=self._cache_day,
        )

    def fetch_profile_for_day(self, day: date, *, force_refresh: bool = False) -> PriceProfile:
        now = time.monotonic()
        if (
            not force_refresh
            and self._cache_profile
            and self._cache_day == day
            and now - self._cache_mono < self._ttl
        ):
            return self._cache_profile

        try:
            profile = self._fetch_energy_charts(day)
            source = "Energy-Charts HU (CC BY 4.0)"
        except Exception as energy_exc:  # noqa: BLE001
            if not self._token:
                self._last_error = str(energy_exc)
                raise
            try:
                profile = self._fetch_entsoe(day)
                source = "ENTSO-E A44 HU fallback"
            except Exception as entsoe_exc:  # noqa: BLE001
                self._last_error = f"Energy-Charts: {energy_exc}; ENTSO-E: {entsoe_exc}"
                raise RuntimeError(self._last_error) from entsoe_exc

        self._cache_profile = profile
        self._cache_day = day
        self._cache_mono = time.monotonic()
        self._last_fetch_mono = self._cache_mono
        self._last_error = None
        self._source = source
        return profile

    def _fetch_energy_charts(self, day: date) -> PriceProfile:
        params = {"bzn": "HU", "start": day.isoformat(), "end": day.isoformat()}
        with httpx.Client(timeout=45.0) as client:
            response = client.get(ENERGY_CHARTS_API, params=params)
            response.raise_for_status()
            payload = response.json()
        if not isinstance(payload, dict):
            raise RuntimeError("Érvénytelen Energy-Charts válasz")
        return _parse_energy_charts_profile(payload, day, self._eur_huf_rate)

    def _fetch_entsoe(self, day: date) -> PriceProfile:
        period_start, period_end = _budapest_day_window_utc(day)
        params = {
            "securityToken": self._token,
            "documentType": "A44",
            "in_Domain": HU_BIDDING_ZONE,
            "out_Domain": HU_BIDDING_ZONE,
            "periodStart": period_start,
            "periodEnd": period_end,
        }
        with httpx.Client(timeout=45.0) as client:
            response = client.get(ENTSOE_API, params=params)
            response.raise_for_status()
            text = response.text
        if "Acknowledgement" in _localname(ET.fromstring(text).tag):
            raise RuntimeError("ENTSO-E elutasítás (token / kvóta / paraméter)")
        raw_points = _parse_a44_points(text)
        if len(raw_points) < 12:
            raise RuntimeError("Nem sikerült 24 órás ENTSO-E árprofilt felépíteni")
        by_hour = {max(0, min(23, pos - 1 if pos >= 1 else pos)): price for pos, price in raw_points}
        known_hours = sorted(by_hour)
        filled: list[float] = []
        last_price = by_hour[known_hours[0]]
        for hour in range(24):
            last_price = by_hour.get(hour, last_price)
            filled.append(last_price)
        return PriceProfile(
            points=[
                PricePoint(
                    hour=hour,
                    price=round(_eur_mwh_to_huf_kwh(price, self._eur_huf_rate), 4),
                )
                for hour, price in enumerate(filled)
            ]
        )

    def fetch_profile_next_hours(
        self, *, force_refresh: bool = False
    ) -> tuple[PriceProfile, date]:
        budapest = ZoneInfo("Europe/Budapest")
        now = datetime.now(budapest)
        target = now.date() + timedelta(days=1) if now.hour >= 12 else now.date()
        return self.fetch_profile_for_day(target, force_refresh=force_refresh), target
