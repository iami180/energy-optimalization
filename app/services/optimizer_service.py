from __future__ import annotations

from statistics import mean

from app.controllers.heating.base_controller import HeatingContext


class OptimizerService:
    """Rule-based 'smart' thermostat without ML."""

    def should_heat(self, ctx: HeatingContext) -> bool:
        inside = ctx.inside_temp_c
        target = ctx.house.target_inside_temp_c
        hour = ctx.hour
        outside = ctx.outside_temps_c
        prices = ctx.prices

        # 1) Comfort floor
        if inside < target - 0.4:
            return True

        # 3) Mild weather ahead → avoid overshoot
        if self._warming_trend(outside, hour) and inside >= target - 0.8:
            return False

        # 2) Pre-heat before expensive block if still cool-ish
        if self._cheap_now_expensive_later(prices, hour) and inside < target + 0.3:
            return True

        # Hysteresis band
        if inside < target - 0.1:
            return True

        return False

    def _lookahead(self, series: list[float], hour: int, window: int) -> list[float]:
        end = min(len(series), hour + window)
        return series[hour:end]

    def _cheap_now_expensive_later(self, prices: list[float], hour: int) -> bool:
        window = self._lookahead(prices, hour, 8)
        if len(window) < 3:
            return False
        current = prices[hour]
        rest = window[1:]
        if not rest:
            return False
        threshold = sorted(prices)[max(0, int(len(prices) * 0.35) - 1)]
        future_high = max(rest)
        return current <= threshold and future_high >= current * 1.15

    def _warming_trend(self, outside: list[float], hour: int) -> bool:
        nxt = self._lookahead(outside, hour, 4)
        if len(nxt) < 2:
            return False
        now = outside[hour]
        return mean(nxt[1:]) >= now + 0.7
