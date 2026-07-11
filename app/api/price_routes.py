from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_spot_monitor
from app.models.price_profile import PriceProfile
from app.schemas.price_monitor import PriceMonitorStatusResponse
from app.services.price_service import PriceService
from app.services.spot_price_monitor_service import SpotPriceMonitorService

router = APIRouter(prefix="/prices", tags=["prices"])


def get_price_service() -> PriceService:
    return PriceService()


@router.get("/test-profile", response_model=PriceProfile)
def test_prices(
    service: PriceService = Depends(get_price_service),
) -> PriceProfile:
    return service.load_test_profile()


@router.get("/monitor-status", response_model=PriceMonitorStatusResponse)
def price_monitor_status(
    spot: SpotPriceMonitorService = Depends(get_spot_monitor),
) -> PriceMonitorStatusResponse:
    snap = spot.snapshot()
    return PriceMonitorStatusResponse(**asdict(snap))


@router.get("/live-profile", response_model=PriceProfile)
def live_price_profile(
    force_refresh: bool = Query(default=False),
    spot: SpotPriceMonitorService = Depends(get_spot_monitor),
) -> PriceProfile:
    """Token-free Energy-Charts HU day-ahead hourly prices in HUF/kWh."""
    try:
        prof, _day = spot.fetch_profile_next_hours(force_refresh=force_refresh)
        return prof
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Élő spot ár nem elérhető: {exc}") from exc
