from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class PriceMonitorStatusResponse(BaseModel):
    configured: bool
    source: str
    ttl_seconds: float
    cached_hit: bool
    cache_age_seconds: float | None = None
    last_fetch_epoch: float | None = Field(
        default=None,
        description="time.monotonic() when last successful fetch finished",
    )
    last_error: str | None = None
    price_day: date | None = None
