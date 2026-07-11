from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_spot_monitor
from app.models.price_profile import PriceProfile
from app.schemas.electricity import ElectricityOptimizeRequest, ElectricityOptimizeResponse
from app.services.electricity_optimizer_service import ElectricityOptimizerService
from app.services.price_service import PriceService
from app.services.spot_price_monitor_service import SpotPriceMonitorService

router = APIRouter(prefix="/electricity", tags=["electricity"])


def get_price_service() -> PriceService:
    return PriceService()


def get_electricity_optimizer() -> ElectricityOptimizerService:
    return ElectricityOptimizerService()


def _resolve_price_profile(
    body: ElectricityOptimizeRequest,
    prices: PriceService,
    spot: SpotPriceMonitorService,
) -> tuple[PriceProfile, str]:
    """Returns (PriceProfile, note_suffix)."""
    extra = ""
    if body.prices is not None:
        return body.prices, ""
    if body.use_live_spot_prices and spot.configured():
        try:
            prof, day = spot.fetch_profile_next_hours()
            return prof, f" Árak: Energy-Charts live, Ft/kWh ({day.isoformat()})."
        except Exception as exc:  # noqa: BLE001
            extra = f" Árak: Energy-Charts sikertelen ({exc}) — tesztprofil."
    elif body.use_live_spot_prices:
        extra = " Árak: az élő spot szolgáltatás nincs konfigurálva — tesztprofil."

    profile = body.prices or prices.load_test_profile()
    return profile, extra


@router.post("/optimize", response_model=ElectricityOptimizeResponse)
def optimize_electricity(
    body: ElectricityOptimizeRequest,
    prices: PriceService = Depends(get_price_service),
    optimizer: ElectricityOptimizerService = Depends(get_electricity_optimizer),
    spot: SpotPriceMonitorService = Depends(get_spot_monitor),
) -> ElectricityOptimizeResponse:
    profile, note_extra = _resolve_price_profile(body, prices, spot)
    hourly = profile.sorted_prices()
    out = optimizer.optimize(
        hourly,
        body.loads,
        body.max_kw_per_hour,
        naive_mode=body.naive_mode,
    )
    if not out.valid:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Érvénytelen ütemezés (időablak / max kW / sorrend)",
                "violations": out.violations,
            },
        )
    merged_notes = (out.notes + note_extra).strip()
    return out.model_copy(update={"notes": merged_notes})
