from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.api.deps import get_spot_monitor
from app.main import app
from app.services.spot_price_monitor_service import SpotPriceMonitorService


def test_live_profile_503_without_token() -> None:
    mock_spot = MagicMock(spec=SpotPriceMonitorService)
    mock_spot.configured.return_value = False
    app.dependency_overrides[get_spot_monitor] = lambda: mock_spot
    try:
        client = TestClient(app)
        resp = client.get("/api/prices/live-profile")
        assert resp.status_code == 503
    finally:
        app.dependency_overrides.clear()
