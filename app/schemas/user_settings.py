from __future__ import annotations

from pydantic import BaseModel, Field


class ApplianceSetting(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    on: bool = False
    kwh: float = Field(gt=0, le=200)
    hours: int = Field(ge=1, le=24)


class UserSettings(BaseModel):
    appliances: list[ApplianceSetting] = Field(default_factory=list, max_length=32)
    max_kw: float = Field(default=12.0, gt=0, le=100)
    use_live_spot: bool = False
    annual_kwh: float = Field(default=3000, ge=0, le=100_000)
    discount_rate: float = Field(default=36, ge=0, le=500)
    market_rate: float = Field(default=70.104, ge=0, le=500)
    standby_w: float = Field(default=25, ge=0, le=2000)
    heating_kwh: float = Field(default=0, ge=0, le=100_000)
    hotwater_kwh: float = Field(default=0, ge=0, le=50_000)
    household_size: int = Field(default=2, ge=1, le=20)
    monthly_water: float = Field(default=8, ge=0, le=500)
    water_rate: float = Field(default=700, ge=0, le=20_000)
    shower_minutes: float = Field(default=8, ge=0, le=60)
    solar_kwp: float = Field(default=0, ge=0, le=100)
    solar_investment: float = Field(default=0, ge=0, le=100_000_000)
    latitude: float = Field(default=47.4979, ge=-90, le=90)
    longitude: float = Field(default=19.0402, ge=-180, le=180)


class UserSettingsResponse(BaseModel):
    found: bool = Field(description="True if saved settings existed for this client")
    settings: UserSettings | None = None
