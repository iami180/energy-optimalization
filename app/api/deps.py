from __future__ import annotations

from app.services.spot_price_monitor_service import SpotPriceMonitorService

_spot_monitor: SpotPriceMonitorService | None = None


def get_spot_monitor() -> SpotPriceMonitorService:
    """Process-wide singleton so cache / poll state is shared."""
    global _spot_monitor
    if _spot_monitor is None:
        _spot_monitor = SpotPriceMonitorService()
    return _spot_monitor
