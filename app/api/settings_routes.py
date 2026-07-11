from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.schemas.user_settings import UserSettings, UserSettingsResponse
from app.services.settings_service import SettingsStore, get_settings_store

router = APIRouter(prefix="/settings", tags=["settings"])


def client_key(request: Request) -> str:
    """Identify the client by IP. Honors X-Forwarded-For when behind a proxy."""
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.get("", response_model=UserSettingsResponse)
def load_settings(
    request: Request,
    store: SettingsStore = Depends(get_settings_store),
) -> UserSettingsResponse:
    raw = store.get(client_key(request))
    if raw is None:
        return UserSettingsResponse(found=False, settings=None)
    return UserSettingsResponse(found=True, settings=UserSettings(**raw))


@router.put("", response_model=UserSettingsResponse)
def save_settings(
    request: Request,
    settings: UserSettings,
    store: SettingsStore = Depends(get_settings_store),
) -> UserSettingsResponse:
    store.put(client_key(request), settings.model_dump())
    return UserSettingsResponse(found=True, settings=settings)
