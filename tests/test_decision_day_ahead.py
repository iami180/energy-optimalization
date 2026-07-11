from __future__ import annotations

from unittest.mock import patch

from app.models.house import House
from app.models.weather_profile import WeatherPoint, WeatherProfile
from app.services.decision_service import DecisionService


def _flat_weather() -> WeatherProfile:
    return WeatherProfile(
        points=[WeatherPoint(hour=h, temperature_c=float(h % 5)) for h in range(24)]
    )


def test_day_ahead_decision_runs_without_network() -> None:
    house = House()

    def _fake_fetch(_self, _lat: float, _lon: float) -> WeatherProfile:
        return _flat_weather()

    with patch(
        "app.services.weather_service.WeatherService.fetch_open_meteo_next_24h",
        _fake_fetch,
    ):
        svc = DecisionService()
        result, note, summary = svc.run_day_ahead(house, 0.0, 0.0)

    assert len(result.hours) == 24
    assert "Open-Meteo" in note
    assert "Optimizer" in summary or "rule" in summary.lower() or "Döntés" in summary
