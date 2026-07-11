from __future__ import annotations

from app.models.house import House
from app.models.price_profile import PricePoint, PriceProfile
from app.models.weather_profile import WeatherPoint, WeatherProfile
from app.services.simulation_service import SimulationService


def _flat_weather(temp: float) -> WeatherProfile:
    return WeatherProfile(
        points=[WeatherPoint(hour=h, temperature_c=temp) for h in range(24)]
    )


def _flat_prices(price: float) -> PriceProfile:
    return PriceProfile(points=[PricePoint(hour=h, price=price) for h in range(24)])


def test_run_day_returns_24_hours_and_non_negative_cost() -> None:
    house = House(
        floor_area_m2=80,
        insulation_level=3,
        target_inside_temp_c=21,
        initial_inside_temp_c=19,
    )
    weather = _flat_weather(0.0)
    prices = _flat_prices(40.0)
    svc = SimulationService()
    result = svc.run_day(house, weather, prices)
    assert len(result.hours) == 24
    assert result.total_cost >= 0
    assert result.baseline_total_cost >= 0
    assert result.hours[0].hour == 0
    assert result.hours[-1].hour == 23


def test_invalid_length_raises() -> None:
    house = House()
    bad_weather = WeatherProfile(points=[WeatherPoint(hour=0, temperature_c=1)])
    prices = _flat_prices(1)
    svc = SimulationService()
    try:
        svc.run_day(house, bad_weather, prices)
    except ValueError as exc:
        assert "24" in str(exc)
    else:
        raise AssertionError("expected ValueError")
