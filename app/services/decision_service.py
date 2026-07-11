from __future__ import annotations

from app.models.house import House
from app.services.forecast_service import ForecastService
from app.services.simulation_service import DaySimulationResult, SimulationService


class DecisionService:
    """Uses forecasts as inputs, then runs the same thermal + optimizer stack."""

    def __init__(
        self,
        simulation: SimulationService | None = None,
        forecast: ForecastService | None = None,
    ) -> None:
        self._simulation = simulation or SimulationService()
        self._forecast = forecast or ForecastService()

    def run_day_ahead(
        self,
        house: House,
        latitude: float,
        longitude: float,
        *,
        use_live_spot_prices: bool = False,
    ) -> tuple[DaySimulationResult, str, str]:
        bundle = self._forecast.build_day_ahead_bundle(
            latitude,
            longitude,
            use_live_spot_prices=use_live_spot_prices,
        )
        result = self._simulation.run_day(house, bundle.weather, bundle.prices)
        forecast_note = (
            f"{bundle.weather_source}. "
            f"Ár előrejelzés: {bundle.price_source}."
        )
        decision_summary = (
            "Döntés: rule-based OptimizerService + ThermalModelService "
            "óra lépésben, a fenti előrejelzett külső hő és árprofil mellett."
        )
        return result, forecast_note, decision_summary
