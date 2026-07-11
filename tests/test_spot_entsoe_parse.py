from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from app.services.spot_price_monitor_service import SpotPriceMonitorService, _parse_a44_points


def test_parse_a44_sample_xml() -> None:
    xml = (Path(__file__).parent / "fixtures" / "entsoe_a44_sample.xml").read_text(encoding="utf-8")
    pts = _parse_a44_points(xml)
    assert len(pts) == 24
    assert pts[0] == (1, 100.0)
    assert pts[-1][0] == 24


def test_fetch_profile_requires_token() -> None:
    svc = SpotPriceMonitorService()
    with pytest.raises(RuntimeError):
        svc.fetch_profile_for_day(date.today())
