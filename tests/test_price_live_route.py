from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.api.deps import get_spot_monitor
from app.main import app
from app.services.spot_price_monitor_service import SpotPriceMonitorService


def test_live_profile_returns_502_when_upstream_fails() -> None:
    mock_spot = MagicMock(spec=SpotPriceMonitorService)
    mock_spot.fetch_profile_next_hours.side_effect = RuntimeError("upstream unavailable")
    app.dependency_overrides[get_spot_monitor] = lambda: mock_spot
    try:
        client = TestClient(app)
        resp = client.get("/api/prices/live-profile")
        assert resp.status_code == 502
    finally:
        app.dependency_overrides.clear()
