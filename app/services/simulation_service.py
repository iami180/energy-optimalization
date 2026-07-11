from __future__ import annotations

from dataclasses import dataclass

from app.controllers.heating.base_controller import HeatingContext, HeatingController
from app.controllers.heating.simulation_controller import SimulationHeatingController
from app.models.house import House
from app.models.price_profile import PriceProfile
from app.models.weather_profile import WeatherProfile
from app.services.thermal_model_service import ThermalModelService


@dataclass
class HourResult:
    hour: int
    outside_temp: float
    inside_temp: float
    heating_on: bool
    price: float
    cost: float


@dataclass
class DaySimulationResult:
    hours: list[HourResult]
    total_cost: float
    baseline_total_cost: float
    savings_vs_baseline: float


class SimulationService:
    def __init__(
        self,
        thermal_model: ThermalModelService | None = None,
        controller: HeatingController | None = None,
    ) -> None:
        self._thermal = thermal_model or ThermalModelService()
        self._controller = controller or SimulationHeatingController()

    def run_day(
        self,
        house: House,
        weather: WeatherProfile,
        prices: PriceProfile,
    ) -> DaySimulationResult:
        outside = weather.sorted_temperatures()
        hourly_prices = prices.sorted_prices()
        if len(outside) != 24 or len(hourly_prices) != 24:
            raise ValueError("Weather and price profiles must contain 24 hourly points")

        hours: list[HourResult] = []
        inside = house.initial_inside_temp_c
        inside_dumb = house.initial_inside_temp_c
        total = 0.0
        total_dumb = 0.0
        u = house.insulation_factor()

        for h in range(24):
            out_t = outside[h]
            price = hourly_prices[h]
            loss = self._thermal.heat_loss_temp_delta_per_hour(inside, out_t, u)

            ctx = HeatingContext(
                hour=h,
                inside_temp_c=inside,
                outside_temps_c=outside,
                prices=hourly_prices,
                house=house,
            )
            heating_on = self._controller.should_heat(ctx)

            if heating_on:
                inside += house.heating_temp_gain_per_hour_c
            inside -= loss
            inside = max(-5.0, min(inside, 30.0))

            cost = (
                house.heating_energy_kwh_per_hour * price if heating_on else 0.0
            )
            total += cost
            hours.append(
                HourResult(
                    hour=h,
                    outside_temp=out_t,
                    inside_temp=round(inside, 2),
                    heating_on=heating_on,
                    price=price,
                    cost=round(cost, 2),
                )
            )

            # Naive thermostat for savings reference
            dumb_on = inside_dumb < house.target_inside_temp_c
            loss_d = self._thermal.heat_loss_temp_delta_per_hour(
                inside_dumb, out_t, u
            )
            if dumb_on:
                inside_dumb += house.heating_temp_gain_per_hour_c
            inside_dumb -= loss_d
            inside_dumb = max(-5.0, min(inside_dumb, 30.0))
            total_dumb += (
                house.heating_energy_kwh_per_hour * price if dumb_on else 0.0
            )

        savings = round(total_dumb - total, 2)
        return DaySimulationResult(
            hours=hours,
            total_cost=round(total, 2),
            baseline_total_cost=round(total_dumb, 2),
            savings_vs_baseline=savings,
        )
