from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.models.price_profile import PriceProfile


Priority = Literal["HIGH", "MED", "LOW"]
NaiveMode = Literal["asap", "evening_18"]


class ShiftableLoad(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    energy_kwh: float = Field(gt=0, le=200)
    duration_hours: int = Field(ge=1, le=24, description="Consecutive clock hours (wrap allowed)")
    priority: Priority = Field(default="MED")
    flexibility: int = Field(default=3, ge=1, le=5, description="1 = kevéssé rugalmas, 5 = nagyon rugalmas")
    earliest_start_hour: int = Field(default=0, ge=0, le=23)
    latest_end_hour: int = Field(default=23, ge=0, le=23)

    @model_validator(mode="after")
    def validate_window_and_power_budget(self) -> ShiftableLoad:
        if not _any_valid_start(
            self.earliest_start_hour,
            self.latest_end_hour,
            self.duration_hours,
        ):
            raise ValueError(
                "Nincs érvényes indulási óra az adott időablak + időtartam mellett (0–23, körbeforduló).",
            )
        return self


class ElectricityOptimizeRequest(BaseModel):
    loads: list[ShiftableLoad] = Field(min_length=1, max_length=12)
    prices: PriceProfile | None = Field(
        default=None,
        description="If omitted, bundled test_prices.json is used",
    )
    use_live_spot_prices: bool = Field(
        default=False,
        description="Ha True: ENTSO-E HU day-ahead (token), hiba esetén tesztprofil",
    )
    max_kw_per_hour: float = Field(
        default=25.0,
        gt=0,
        le=100,
        description="Hard cap: óránkénti összesített átlag kW",
    )
    naive_mode: NaiveMode = Field(
        default="evening_18",
        description="Naív összehasonlítás: ASAP vagy 18h körüli próbálkozás",
    )


class ElectricityHourRow(BaseModel):
    hour: int
    price: float
    scheduled_kwh: float = Field(description="Sum of allocated shiftable energy this hour")
    load_names: list[str] = Field(default_factory=list)


class ScheduledBlock(BaseModel):
    name: str
    start_hour: int = Field(ge=0, le=23)
    duration_hours: int = Field(ge=1, le=24)
    end_hour_inclusive: int = Field(ge=0, le=23)
    priority: Priority
    flexibility: int
    average_price: float
    energy_cost: float


class ElectricityOptimizeResponse(BaseModel):
    hours: list[ElectricityHourRow]
    total_cost_optimized: float
    total_cost_evening_baseline: float = Field(
        description="Naív ütemezés költsége a választott naive_mode szerint",
    )
    savings_vs_baseline: float
    naive_mode_used: NaiveMode = "evening_18"
    valid: bool = True
    violations: list[str] = Field(default_factory=list)
    optimal_schedule: list[ScheduledBlock] = Field(default_factory=list)
    naive_schedule: list[ScheduledBlock] = Field(default_factory=list)
    explanations: list[str] = Field(default_factory=list)
    notes: str = ""


def _hour_in_window(h: int, es: int, le: int) -> bool:
    if es <= le:
        return es <= h <= le
    return h >= es or h <= le


def _occupied_hours(start: int, duration: int) -> list[int]:
    return [(start + i) % 24 for i in range(duration)]


def _any_valid_start(es: int, le: int, duration: int) -> bool:
    for s in range(24):
        ok = True
        for h in _occupied_hours(s, duration):
            if not _hour_in_window(h, es, le):
                ok = False
                break
        if ok:
            return True
    return False
