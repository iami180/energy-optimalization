from __future__ import annotations

from pydantic import BaseModel, Field


class WeatherPoint(BaseModel):
    hour: int = Field(ge=0, le=23)
    temperature_c: float


class WeatherProfile(BaseModel):
    points: list[WeatherPoint]

    def sorted_temperatures(self) -> list[float]:
        ordered = sorted(self.points, key=lambda p: p.hour)
        return [p.temperature_c for p in ordered]
