from __future__ import annotations

from dataclasses import dataclass

from app.models.price_profile import PriceProfile
from app.models.weather_profile import WeatherProfile
from app.services.price_service import PriceService
from app.services.spot_price_monitor_service import SpotPriceMonitorService
from app.services.weather_service import WeatherService


@dataclass
class DayAheadForecastBundle:
    """Hourly inputs for the next 24 hours used by the decision engine."""

    weather: WeatherProfile
    prices: PriceProfile
    weather_source: str
    price_source: str


class ForecastService:
    """Outdoor forecast (Open-Meteo) + hourly prices (test bundle or ENTSO-E HU spot)."""

    def __init__(
        self,
        weather_service: WeatherService | None = None,
        price_service: PriceService | None = None,
        spot_service: SpotPriceMonitorService | None = None,
    ) -> None:
        self._weather = weather_service or WeatherService()
        self._prices = price_service or PriceService()
        self._spot = spot_service

    def build_day_ahead_bundle(
        self,
        latitude: float,
        longitude: float,
        *,
        use_live_spot_prices: bool = False,
    ) -> DayAheadForecastBundle:
        weather = self._weather.fetch_open_meteo_next_24h(latitude, longitude)

        price_source: str
        prices: PriceProfile

        if use_live_spot_prices and self._spot and self._spot.configured():
            try:
                prof, day = self._spot.fetch_profile_next_hours()
                prices = prof
                price_source = (
                    f"ENTSO-E HU day-ahead (EUR/MWh), nap: {day.isoformat()}, "
                    f"cache TTL {int(self._spot.cache_ttl_seconds)}s"
                )
            except Exception as exc:  # noqa: BLE001
                prices = self._prices.load_test_profile()
                price_source = f"Fallback test_prices.json — spot hiba: {exc}"
        elif use_live_spot_prices:
            prices = self._prices.load_test_profile()
            price_source = (
                "Fallback test_prices.json — állíts ENTSOE_SECURITY_TOKEN-t "
                "(ENTSO-E Transparency API token)"
            )
        else:
            prices = self._prices.load_test_profile()
            price_source = "Bundled test_prices.json (statikus demo)"

        return DayAheadForecastBundle(
            weather=weather,
            prices=prices,
            weather_source=f"Open-Meteo forecast @ ({latitude:.4f}, {longitude:.4f})",
            price_source=price_source,
        )
