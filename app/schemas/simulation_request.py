from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.house import House
from app.models.price_profile import PriceProfile
from app.models.weather_profile import WeatherProfile


class SimulationRunRequest(BaseModel):
    house: House
    weather: WeatherProfile | None = Field(
        default=None,
        description="If null, bundled test profile is used",
    )
    prices: PriceProfile | None = Field(
        default=None,
        description="If null, bundled test profile is used",
    )
