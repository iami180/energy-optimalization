from __future__ import annotations

from pydantic import BaseModel, Field


class ApplianceSetting(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    on: bool = False
    kwh: float = Field(gt=0, le=200)
    hours: int = Field(ge=1, le=24)


class UserSettings(BaseModel):
    appliances: list[ApplianceSetting] = Field(default_factory=list, max_length=32)
    max_kw: float = Field(default=12.0, gt=0, le=100)
    use_live_spot: bool = False


class UserSettingsResponse(BaseModel):
    found: bool = Field(description="True if saved settings existed for this client")
    settings: UserSettings | None = None
