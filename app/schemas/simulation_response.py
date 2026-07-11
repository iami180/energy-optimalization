from __future__ import annotations

from pydantic import BaseModel, Field


class HourlySimulationRow(BaseModel):
    hour: int
    outside_temp: float
    inside_temp: float
    heating_on: bool
    price: float
    cost: float


class SimulationRunResponse(BaseModel):
    hours: list[HourlySimulationRow]
    total_cost: float
    baseline_total_cost: float = Field(
        description="Cost with naive thermostat (same physics)",
    )
    savings_vs_baseline: float = Field(
        description="Positive means optimizer spent less",
    )
    forecast_note: str | None = Field(
        default=None,
        description="Filled when response used day-ahead forecast inputs",
    )
    decision_summary: str | None = Field(
        default=None,
        description="How the control decision was produced (rules + model)",
    )
