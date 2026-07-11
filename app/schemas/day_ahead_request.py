from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.house import House


class DayAheadDecisionRequest(BaseModel):
    house: House
    latitude: float = Field(default=47.4979, description="Open-Meteo grid point")
    longitude: float = Field(default=19.0402)
    use_live_spot_prices: bool = Field(
        default=False,
        description="Ha True: ENTSO-E HU day-ahead (ENTSOE_SECURITY_TOKEN), hiba esetén tesztprofil",
    )
