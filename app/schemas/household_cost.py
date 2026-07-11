from __future__ import annotations

from pydantic import BaseModel, Field


class HouseholdCostRequest(BaseModel):
    annual_consumption_kwh: float = Field(default=3000, ge=0, le=100_000)
    discounted_quota_kwh: float = Field(default=2523, ge=0, le=100_000)
    discounted_rate_huf_kwh: float = Field(default=36.0, ge=0, le=500)
    above_quota_rate_huf_kwh: float = Field(default=70.104, ge=0, le=500)
    standby_power_w: float = Field(default=25, ge=0, le=2000)
    electric_heating_kwh_year: float = Field(default=0, ge=0, le=100_000)
    heating_setback_c: float = Field(default=1, ge=0, le=5)
    hot_water_kwh_year: float = Field(default=0, ge=0, le=50_000)
    household_size: int = Field(default=2, ge=1, le=20)
    monthly_water_m3: float = Field(default=8, ge=0, le=500)
    water_rate_huf_m3: float = Field(default=700, ge=0, le=20_000)
    shower_minutes_per_person_day: float = Field(default=8, ge=0, le=60)
    latitude: float = Field(default=47.4979, ge=-90, le=90)
    longitude: float = Field(default=19.0402, ge=-180, le=180)
    solar_system_kwp: float = Field(default=0, ge=0, le=100)
    solar_investment_huf: float = Field(default=0, ge=0, le=100_000_000)


class SavingOpportunity(BaseModel):
    key: str
    title: str
    annual_saving_huf: float
    annual_saving_kwh: float
    action: str
    assumption: str
    category: str = "energy"
    investment_huf: float = 0
    payback_years: float | None = None


class HouseholdCostResponse(BaseModel):
    annual_cost_huf: float
    monthly_average_cost_huf: float
    discounted_kwh: float
    above_quota_kwh: float
    marginal_rate_huf_kwh: float
    opportunities: list[SavingOpportunity]
    potential_annual_saving_huf: float
    potential_annual_saving_kwh: float
    disclaimer: str
    total_annual_household_spend_huf: float
    savings_rate_percent: float
    weather_summary: str | None = None
    solar_yield_kwh_year: float | None = None
    data_sources: list[str] = Field(default_factory=list)
    category_spend_huf: dict[str, float] = Field(default_factory=dict)
