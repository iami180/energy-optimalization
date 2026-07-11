from __future__ import annotations

import os
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime, timedelta, time as dt_time
from zoneinfo import ZoneInfo

import httpx

from app.models.price_profile import PricePoint, PriceProfile

ENTSOE_API = "https://web-api.tp.entsoe.eu/api"
HU_BIDDING_ZONE = "10Y1001A1001A82H"  # Hungary


def _localname(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _parse_a44_points(xml_text: str) -> list[tuple[int, float]]:
    """Return (position, price_eur_per_mwh) pairs from ENTSO-E A44 XML."""
    root = ET.fromstring(xml_text)
    points: list[tuple[int, float]] = []
    for el in root.iter():
        if _localname(el.tag) != "Point":
            continue
        pos_s = None
        price_s = None
        for ch in el:
            ln = _localname(ch.tag)
            if ln == "position":
                pos_s = ch.text
            elif ln == "price.amount":
                price_s = ch.text
        if not pos_s or not price_s:
            continue
        try:
            pos = int(pos_s)
            price = float(price_s)
        except ValueError:
            continue
        points.append((pos, price))
    points.sort(key=lambda x: x[0])
    return points


def _budapest_day_window_utc(day: date) -> tuple[str, str]:
    """ENTSO-E period params (YYYYMMDDHHmm) in UTC for Budapest calendar day."""
    bud = ZoneInfo("Europe/Budapest")
    utc = ZoneInfo("UTC")
    start_local = datetime.combine(day, dt_time.min, tzinfo=bud)
    end_local = start_local + timedelta(days=1)
    start_utc = start_local.astimezone(utc)
    end_utc = end_local.astimezone(utc)
    fmt = "%Y%m%d%H%M"
    return start_utc.strftime(fmt), end_utc.strftime(fmt)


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
    """
    Polls ENTSO-E Transparency (A44) for HU day-ahead hourly prices.
    Requires ENTSOE_SECURITY_TOKEN env (free registration on ENTSO-E).
    """

    def __init__(self, ttl_seconds: float = 3600.0) -> None:
        self._ttl = ttl_seconds
        self._token = os.environ.get("ENTSOE_SECURITY_TOKEN", "").strip()
        self._cache_profile: PriceProfile | None = None
        self._cache_day: date | None = None
        self._cache_mono: float = 0.0
        self._last_error: str | None = None
        self._last_fetch_mono: float | None = None

    def configured(self) -> bool:
        return bool(self._token)

    @property
    def cache_ttl_seconds(self) -> float:
        return self._ttl

    def snapshot(self) -> SpotMonitorSnapshot:
        now = time.monotonic()
        age = (now - self._cache_mono) if self._cache_mono else None
        return SpotMonitorSnapshot(
            configured=self.configured(),
            source="ENTSO-E A44 HU" if self.configured() else "not_configured",
            last_fetch_epoch=self._last_fetch_mono,
            cache_age_seconds=age,
            ttl_seconds=self._ttl,
            cached_hit=self._cache_profile is not None and age is not None and age < self._ttl,
            last_error=self._last_error,
            price_day=self._cache_day,
        )

    def fetch_profile_for_day(
        self,
        day: date,
        *,
        force_refresh: bool = False,
    ) -> PriceProfile:
        """24 hourly PricePoints (hour 0..23) for the given Budapest calendar day."""
        if not self.configured():
            raise RuntimeError("ENTSOE_SECURITY_TOKEN nincs beállítva")

        now = time.monotonic()
        if (
            not force_refresh
            and self._cache_profile
            and self._cache_day == day
            and (now - self._cache_mono) < self._ttl
        ):
            return self._cache_profile

        period_start, period_end = _budapest_day_window_utc(day)
        params = {
            "securityToken": self._token,
            "documentType": "A44",
            "in_Domain": HU_BIDDING_ZONE,
            "out_Domain": HU_BIDDING_ZONE,
            "periodStart": period_start,
            "periodEnd": period_end,
        }
        try:
            with httpx.Client(timeout=45.0) as client:
                resp = client.get(ENTSOE_API, params=params)
                resp.raise_for_status()
                text = resp.text
        except Exception as exc:  # noqa: BLE001
            self._last_error = str(exc)
            raise

        root = ET.fromstring(text)
        root_ln = _localname(root.tag)
        if "Acknowledgement" in root_ln:
            self._last_error = text[:400]
            raise RuntimeError("ENTSO-E elutasítás (token / kvóta / paraméter)")

        if "No matching data found" in text or "No valid login" in text:
            self._last_error = text[:240]
            raise RuntimeError("ENTSO-E válasz hiba (token / időszak / adathiány)")

        raw_points = _parse_a44_points(text)
        if len(raw_points) < 12:
            self._last_error = f"Csak {len(raw_points)} árpont érkezett"
            raise RuntimeError("Nem sikerült 24 órás árprofilt felépíteni")

        # ENTSO-E positions are usually 1..24 for PT60M
        by_hour: dict[int, float] = {}
        for pos, price in raw_points:
            hour_index = pos - 1 if pos >= 1 else pos
            hour_index = max(0, min(23, hour_index))
            by_hour[hour_index] = price

        hours_sorted = sorted(by_hour.keys())
        if len(hours_sorted) < 12:
            self._last_error = "Hiányos órák a válaszban"
            raise RuntimeError("Hiányos óránkénti árak")

        # Fill 0..23 with nearest known if gaps (rare)
        filled: list[float] = []
        last_p = by_hour[hours_sorted[0]]
        for h in range(24):
            if h in by_hour:
                last_p = by_hour[h]
            filled.append(last_p)

        profile = PriceProfile(
            points=[PricePoint(hour=h, price=float(p)) for h, p in enumerate(filled)],
        )
        self._cache_profile = profile
        self._cache_day = day
        self._cache_mono = time.monotonic()
        self._last_fetch_mono = self._cache_mono
        self._last_error = None
        return profile

    def fetch_profile_next_hours(
        self,
        *,
        force_refresh: bool = False,
    ) -> tuple[PriceProfile, date]:
        """
        Prefer **tomorrow** Budapest day-ahead if local time is after 12:00,
        otherwise **today** — simple heuristic for demo portfolios.
        """
        bud = ZoneInfo("Europe/Budapest")
        now = datetime.now(bud)
        use_tomorrow = now.hour >= 12
        target = (now.date() + timedelta(days=1)) if use_tomorrow else now.date()
        return self.fetch_profile_for_day(target, force_refresh=force_refresh), target
