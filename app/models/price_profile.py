from __future__ import annotations

from pydantic import BaseModel, Field


class PricePoint(BaseModel):
    hour: int = Field(ge=0, le=23)
    price: float = Field(ge=0, description="Energy price per kWh (arbitrary currency)")


class PriceProfile(BaseModel):
    points: list[PricePoint]

    def sorted_prices(self) -> list[float]:
        ordered = sorted(self.points, key=lambda p: p.hour)
        return [p.price for p in ordered]
