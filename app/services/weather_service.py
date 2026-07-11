from __future__ import annotations

import json
from pathlib import Path

import httpx

from app.models.weather_profile import WeatherPoint, WeatherProfile

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


class WeatherService:
    """Loads bundled test data or pulls hourly temperatures from Open-Meteo."""

    def __init__(self, data_dir: Path | None = None) -> None:
        root = Path(__file__).resolve().parents[2]
        self._data_dir = data_dir or (root / "data")

    def load_test_profile(self) -> WeatherProfile:
        path = self._data_dir / "test_weather.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        return WeatherProfile.model_validate(raw)

    def fetch_open_meteo_next_24h(
        self,
        latitude: float,
        longitude: float,
    ) -> WeatherProfile:
        """First 24 hourly samples from Open-Meteo (forecast)."""
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": "temperature_2m",
            "forecast_days": 2,
            "timezone": "auto",
        }
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(OPEN_METEO_URL, params=params)
            resp.raise_for_status()
            payload = resp.json()
        temps = payload["hourly"]["temperature_2m"][:24]
        points = [
            WeatherPoint(hour=h, temperature_c=float(t)) for h, t in enumerate(temps)
        ]
        return WeatherProfile(points=points)
