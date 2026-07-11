from __future__ import annotations

from fastapi import APIRouter, Depends

from app.schemas.simulation_request import SimulationRunRequest
from app.schemas.simulation_response import HourlySimulationRow, SimulationRunResponse
from app.services.price_service import PriceService
from app.services.simulation_service import SimulationService
from app.services.weather_service import WeatherService

router = APIRouter(tags=["simulations"])


def get_simulation_service() -> SimulationService:
    return SimulationService()


def get_weather_service() -> WeatherService:
    return WeatherService()


def get_price_service() -> PriceService:
    return PriceService()


@router.post(
    "/simulations/run",
    response_model=SimulationRunResponse,
)
def run_simulation(
    body: SimulationRunRequest,
    simulation: SimulationService = Depends(get_simulation_service),
    weather_service: WeatherService = Depends(get_weather_service),
    price_service: PriceService = Depends(get_price_service),
) -> SimulationRunResponse:
    weather = body.weather or weather_service.load_test_profile()
    prices = body.prices or price_service.load_test_profile()
    result = simulation.run_day(body.house, weather, prices)
    rows = [
        HourlySimulationRow(
            hour=h.hour,
            outside_temp=h.outside_temp,
            inside_temp=h.inside_temp,
            heating_on=h.heating_on,
            price=h.price,
            cost=h.cost,
        )
        for h in result.hours
    ]
    return SimulationRunResponse(
        hours=rows,
        total_cost=result.total_cost,
        baseline_total_cost=result.baseline_total_cost,
        savings_vs_baseline=result.savings_vs_baseline,
    )
