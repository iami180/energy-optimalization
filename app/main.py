from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    decision_routes,
    electricity_routes,
    household_routes,
    price_routes,
    settings_routes,
    simulation_routes,
    weather_routes,
)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(
    title="Home Energy Optimizer",
    version="0.1.0",
    description="24h thermal simulation with rule-based optimizer and FastAPI surface",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(simulation_routes.router, prefix="/api")
app.include_router(weather_routes.router, prefix="/api")
app.include_router(price_routes.router, prefix="/api")
app.include_router(electricity_routes.router, prefix="/api")
app.include_router(household_routes.router, prefix="/api")
app.include_router(decision_routes.router, prefix="/api")
app.include_router(settings_routes.router, prefix="/api")


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    """Send the bare domain to the dashboard."""
    return RedirectResponse(url="/dashboard/")


if FRONTEND_DIR.exists():
    app.mount(
        "/dashboard",
        StaticFiles(directory=str(FRONTEND_DIR), html=True),
        name="frontend",
    )
