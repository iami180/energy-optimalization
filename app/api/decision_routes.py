from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_spot_monitor
from app.schemas.day_ahead_request import DayAheadDecisionRequest
from app.schemas.simulation_response import HourlySimulationRow, SimulationRunResponse
from app.services.decision_service import DecisionService
from app.services.forecast_service import ForecastService
from app.services.spot_price_monitor_service import SpotPriceMonitorService


router = APIRouter(tags=["decisions"])


def get_forecast_service(
    spot: SpotPriceMonitorService = Depends(get_spot_monitor),
) -> ForecastService:
    return ForecastService(spot_service=spot)


def get_decision_service(
    forecast: ForecastService = Depends(get_forecast_service),
) -> DecisionService:
    return DecisionService(forecast=forecast)


@router.post("/decisions/day-ahead", response_model=SimulationRunResponse)
def day_ahead_decision(
    body: DayAheadDecisionRequest,
    decisions: DecisionService = Depends(get_decision_service),
) -> SimulationRunResponse:
    result, forecast_note, decision_summary = decisions.run_day_ahead(
        body.house,
        body.latitude,
        body.longitude,
        use_live_spot_prices=body.use_live_spot_prices,
    )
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
        forecast_note=forecast_note,
        decision_summary=decision_summary,
    )
