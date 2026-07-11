from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.electricity import (
    ElectricityHourRow,
    ElectricityOptimizeResponse,
    NaiveMode,
    ScheduledBlock,
    ShiftableLoad,
)
from app.schemas.electricity import _hour_in_window, _occupied_hours

PR_RANK = {"HIGH": 0, "MED": 1, "LOW": 2}


@dataclass
class _HourBucket:
    kw: float = 0.0
    kwh: float = 0.0
    load_names: list[str] = field(default_factory=list)


def _fresh_buckets() -> list[_HourBucket]:
    return [_HourBucket() for _ in range(24)]


def _sort_loads(loads: list[ShiftableLoad]) -> list[ShiftableLoad]:
    return sorted(
        loads,
        key=lambda l: (PR_RANK[l.priority], l.flexibility, l.name),
    )


def _valid_starts(load: ShiftableLoad) -> list[int]:
    d = load.duration_hours
    es, le = load.earliest_start_hour, load.latest_end_hour
    return [
        s
        for s in range(24)
        if all(_hour_in_window(h, es, le) for h in _occupied_hours(s, d))
    ]


def _can_place(
    buckets: list[_HourBucket],
    start: int,
    duration: int,
    power_kw: float,
    max_kw: float,
) -> bool:
    if power_kw - max_kw > 1e-6:
        return False
    for h in _occupied_hours(start, duration):
        if buckets[h].kw + power_kw > max_kw + 1e-6:
            return False
    return True


def _place(
    buckets: list[_HourBucket],
    start: int,
    duration: int,
    power_kw: float,
    name: str,
    kwh_per_h: float,
) -> None:
    for h in _occupied_hours(start, duration):
        buckets[h].kw += power_kw
        buckets[h].kwh += kwh_per_h
        buckets[h].load_names.append(name)


def _window_cost(prices: list[float], start: int, duration: int, power_kw: float) -> float:
    return power_kw * sum(prices[h] for h in _occupied_hours(start, duration))


def _build_schedule_rows(
    loads_with_starts: list[tuple[ShiftableLoad, int]],
    prices: list[float],
) -> list[ScheduledBlock]:
    rows: list[ScheduledBlock] = []
    for load, start in loads_with_starts:
        d = load.duration_hours
        power_kw = load.energy_kwh / d
        occ = _occupied_hours(start, d)
        avg_p = sum(prices[h] for h in occ) / len(occ)
        cost = _window_cost(prices, start, d, power_kw)
        rows.append(
            ScheduledBlock(
                name=load.name,
                start_hour=start,
                duration_hours=d,
                end_hour_inclusive=occ[-1],
                priority=load.priority,
                flexibility=load.flexibility,
                average_price=round(avg_p, 4),
                energy_cost=round(cost, 2),
            )
        )
    return rows


class ElectricityOptimizerService:
    """Greedy scheduler with hard kW cap, time windows, priorities, and naive baselines."""

    def optimize(
        self,
        hourly_prices: list[float],
        loads: list[ShiftableLoad],
        max_kw_per_hour: float,
        *,
        naive_mode: NaiveMode = "evening_18",
    ) -> ElectricityOptimizeResponse:
        if len(hourly_prices) != 24:
            raise ValueError("Expected 24 hourly prices")

        opt_buckets, opt_plan, opt_viol = self._schedule_optimal(hourly_prices, loads, max_kw_per_hour)
        naive_buckets, naive_plan, naive_viol = self._schedule_naive(
            hourly_prices,
            loads,
            max_kw_per_hour,
            naive_mode,
        )

        violations = [*opt_viol, *naive_viol]
        valid = not opt_viol and not naive_viol

        opt_cost = self._total_cost(hourly_prices, opt_buckets) if valid else 0.0
        naive_cost = self._total_cost(hourly_prices, naive_buckets) if valid else 0.0

        hours_out = [
            ElectricityHourRow(
                hour=h,
                price=hourly_prices[h],
                scheduled_kwh=round(opt_buckets[h].kwh, 3) if valid else 0.0,
                load_names=list(dict.fromkeys(opt_buckets[h].load_names)) if valid else [],
            )
            for h in range(24)
        ]

        savings = round(naive_cost - opt_cost, 2) if valid else 0.0

        explanations: list[str] = []
        if valid:
            explanations.append(
                "Optimalizáló: prioritás (HIGH→LOW) + rugalmasság (kisebb szám előbb), "
                "majd minden teherre a legolcsóbb, max kW + időablak szerint engedett ablak.",
            )
            for row in opt_plan:
                explanations.append(
                    f"{row.name} → olcsó / engedett sávba helyezve "
                    f"({row.start_hour}:00–{row.end_hour_inclusive}:00, átlagár {row.average_price}).",
                )
            explanations.append(
                f"Naív ({naive_mode}): összehasonlító ütemezés ugyanazzal a kW plafonnal és időablakkal.",
            )

        return ElectricityOptimizeResponse(
            hours=hours_out,
            total_cost_optimized=round(opt_cost, 2),
            total_cost_evening_baseline=round(naive_cost, 2),
            savings_vs_baseline=savings,
            naive_mode_used=naive_mode,
            valid=valid,
            violations=violations,
            optimal_schedule=opt_plan if valid else [],
            naive_schedule=naive_plan if valid else [],
            explanations=explanations,
            notes="",
        )

    def _total_cost(self, prices: list[float], buckets: list[_HourBucket]) -> float:
        total = 0.0
        for h in range(24):
            total += buckets[h].kwh * prices[h]
        return total

    def _schedule_optimal(
        self,
        prices: list[float],
        loads: list[ShiftableLoad],
        max_kw: float,
    ) -> tuple[list[_HourBucket], list[ScheduledBlock], list[str]]:
        buckets = _fresh_buckets()
        placements: list[tuple[ShiftableLoad, int]] = []
        viol: list[str] = []
        for load in _sort_loads(loads):
            d = load.duration_hours
            power_kw = load.energy_kwh / d
            if power_kw - max_kw > 1e-6:
                viol.append(f"{load.name}: {power_kw:.2f} kW > max {max_kw} kW — lehetetlen.")
                return _fresh_buckets(), [], viol
            best_start: int | None = None
            best_cost = float("inf")
            for s in _valid_starts(load):
                if not _can_place(buckets, s, d, power_kw, max_kw):
                    continue
                cost = _window_cost(prices, s, d, power_kw)
                if cost < best_cost:
                    best_cost = cost
                    best_start = s
            if best_start is None:
                viol.append(
                    f"{load.name}: nincs ütemezhető ablak (időablak + max kW + már lefoglalt terhek).",
                )
                return _fresh_buckets(), [], viol
            _place(buckets, best_start, d, power_kw, load.name, load.energy_kwh / d)
            placements.append((load, best_start))
        return buckets, _build_schedule_rows(placements, prices), []

    def _schedule_naive(
        self,
        prices: list[float],
        loads: list[ShiftableLoad],
        max_kw: float,
        mode: NaiveMode,
    ) -> tuple[list[_HourBucket], list[ScheduledBlock], list[str]]:
        buckets = _fresh_buckets()
        placements: list[tuple[ShiftableLoad, int]] = []
        viol: list[str] = []
        ordered = _sort_loads(loads)
        for load in ordered:
            d = load.duration_hours
            power_kw = load.energy_kwh / d
            if power_kw - max_kw > 1e-6:
                viol.append(f"{load.name}: {power_kw:.2f} kW > max {max_kw} kW — lehetetlen.")
                return _fresh_buckets(), [], viol
            starts = _valid_starts(load)
            if not starts:
                viol.append(f"{load.name}: üres időablak.")
                return _fresh_buckets(), [], viol
            chosen: int | None = None
            if mode == "asap":
                for s in sorted(starts):
                    if _can_place(buckets, s, d, power_kw, max_kw):
                        chosen = s
                        break
            else:
                pref = min(18, 24 - d)
                evening_first = [s for s in starts if s <= pref]
                evening_first.sort(reverse=True)
                seq = evening_first + [s for s in sorted(starts) if s not in evening_first]
                for s in seq:
                    if _can_place(buckets, s, d, power_kw, max_kw):
                        chosen = s
                        break
            if chosen is None:
                viol.append(f"{load.name}: naív módban sem fért el (max kW / sorrend).")
                return _fresh_buckets(), [], viol
            _place(buckets, chosen, d, power_kw, load.name, load.energy_kwh / d)
            placements.append((load, chosen))
        return buckets, _build_schedule_rows(placements, prices), []
