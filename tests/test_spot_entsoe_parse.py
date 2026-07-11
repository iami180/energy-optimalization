from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.services.spot_price_monitor_service import (
    SpotPriceMonitorService,
    _parse_a44_points,
    _parse_energy_charts_profile,
)


def test_parse_a44_sample_xml() -> None:
    xml = (Path(__file__).parent / "fixtures" / "entsoe_a44_sample.xml").read_text(encoding="utf-8")
    pts = _parse_a44_points(xml)
    assert len(pts) == 24
    assert pts[0] == (1, 100.0)
    assert pts[-1][0] == 24


def test_service_is_configured_without_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENTSOE_SECURITY_TOKEN", raising=False)
    svc = SpotPriceMonitorService()
    assert svc.configured() is True


def test_energy_charts_quarters_are_hourly_huf_kwh() -> None:
    day = date(2026, 7, 11)
    start = datetime(2026, 7, 11, tzinfo=ZoneInfo("Europe/Budapest"))
    timestamps = [int((start + timedelta(minutes=15 * i)).timestamp()) for i in range(96)]
    prices = [100.0 + (i % 4) for i in range(96)]

    profile = _parse_energy_charts_profile(
        {"unix_seconds": timestamps, "price": prices}, day, eur_huf_rate=400
    )

    assert len(profile.points) == 24
    assert profile.points[0].price == pytest.approx(40.6)
    assert profile.points[23].hour == 23


def test_negative_spot_price_is_supported() -> None:
    day = date(2026, 7, 11)
    start = datetime(2026, 7, 11, tzinfo=ZoneInfo("Europe/Budapest"))
    timestamps = [int((start + timedelta(minutes=15 * i)).timestamp()) for i in range(96)]
    profile = _parse_energy_charts_profile(
        {"unix_seconds": timestamps, "price": [-10.0] * 96}, day, eur_huf_rate=400
    )
    assert profile.points[0].price == -4.0
