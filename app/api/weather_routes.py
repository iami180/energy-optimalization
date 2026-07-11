from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.models.weather_profile import WeatherProfile
from app.services.weather_service import WeatherService

router = APIRouter(prefix="/weather", tags=["weather"])


def get_weather_service() -> WeatherService:
    return WeatherService()


@router.get("/test-profile", response_model=WeatherProfile)
def test_profile(
    service: WeatherService = Depends(get_weather_service),
) -> WeatherProfile:
    return service.load_test_profile()


@router.get("/open-meteo", response_model=WeatherProfile)
def open_meteo_profile(
    latitude: float = Query(default=47.4979, description="Example: Budapest"),
    longitude: float = Query(default=19.0402),
    service: WeatherService = Depends(get_weather_service),
) -> WeatherProfile:
    return service.fetch_open_meteo_next_24h(latitude, longitude)
