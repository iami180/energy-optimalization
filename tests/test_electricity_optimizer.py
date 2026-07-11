from __future__ import annotations

import pytest

from app.schemas.electricity import ShiftableLoad
from app.services.electricity_optimizer_service import ElectricityOptimizerService


def test_cheaper_than_evening_baseline() -> None:
    prices = [float(h) for h in range(24)]  # cheap at night
    loads = [ShiftableLoad(name="EV", energy_kwh=24.0, duration_hours=6)]
    svc = ElectricityOptimizerService()
    out = svc.optimize(prices, loads, max_kw_per_hour=50.0, naive_mode="evening_18")
    assert out.valid
    assert out.total_cost_optimized <= out.total_cost_evening_baseline + 1e-6
    assert len(out.hours) == 24
    assert sum(h.scheduled_kwh for h in out.hours) == 24.0
    assert out.optimal_schedule and out.naive_schedule


def test_respects_max_kw_sequential() -> None:
    prices = [40.0] * 24
    loads = [
        ShiftableLoad(name="A", energy_kwh=10.0, duration_hours=2, priority="HIGH", flexibility=1),
        ShiftableLoad(name="B", energy_kwh=10.0, duration_hours=2, priority="HIGH", flexibility=1),
    ]
    svc = ElectricityOptimizerService()
    out = svc.optimize(prices, loads, max_kw_per_hour=6.0, naive_mode="asap")
    assert out.valid
    assert out.total_cost_optimized >= 0


def test_invalid_when_device_exceeds_plate() -> None:
    prices = [40.0] * 24
    loads = [ShiftableLoad(name="Big", energy_kwh=40.0, duration_hours=2)]
    svc = ElectricityOptimizerService()
    out = svc.optimize(prices, loads, max_kw_per_hour=10.0)
    assert out.valid is False
    assert out.violations


def test_shiftable_load_invalid_window_raises() -> None:
    with pytest.raises(ValueError):
        ShiftableLoad(
            name="X",
            energy_kwh=5,
            duration_hours=10,
            earliest_start_hour=10,
            latest_end_hour=12,
        )
