from __future__ import annotations

import httpx

from app.schemas.household_cost import (
    HouseholdCostRequest,
    HouseholdCostResponse,
    SavingOpportunity,
)


class HouseholdCostService:
    """Transparent household bill estimate and actionable efficiency opportunities."""

    def analyze(self, body: HouseholdCostRequest) -> HouseholdCostResponse:
        discounted = min(body.annual_consumption_kwh, body.discounted_quota_kwh)
        above = max(0.0, body.annual_consumption_kwh - body.discounted_quota_kwh)
        annual_cost = (
            discounted * body.discounted_rate_huf_kwh
            + above * body.above_quota_rate_huf_kwh
        )
        marginal_rate = (
            body.above_quota_rate_huf_kwh
            if above > 0
            else body.discounted_rate_huf_kwh
        )

        def avoided_electricity_cost(saved_kwh: float) -> float:
            """Remove expensive above-quota kWh first, then discounted consumption."""
            expensive = min(saved_kwh, above)
            discounted_part = max(0.0, min(saved_kwh - expensive, discounted))
            return (
                expensive * body.above_quota_rate_huf_kwh
                + discounted_part * body.discounted_rate_huf_kwh
            )

        opportunities: list[SavingOpportunity] = []
        # An 80% avoidable share is deliberately conservative: routers and safety devices stay on.
        standby_kwh = body.standby_power_w * 24 * 365 / 1000 * 0.8
        if standby_kwh >= 1:
            opportunities.append(
                SavingOpportunity(
                    key="standby",
                    title="Felesleges készenléti fogyasztás",
                    annual_saving_huf=round(avoided_electricity_cost(standby_kwh)),
                    annual_saving_kwh=round(standby_kwh, 1),
                    action="Kapcsolható elosztóval vagy okoskonnektorral kapcsold le a nem szükséges eszközöket.",
                    assumption="A megadott készenléti teljesítmény 80%-a kikapcsolható egész évben.",
                    category="energy",
                )
            )

        # Common engineering rule of thumb: roughly 6% heating energy per 1 °C setback.
        heating_kwh = body.electric_heating_kwh_year * min(body.heating_setback_c * 0.06, 0.25)
        if heating_kwh >= 1:
            opportunities.append(
                SavingOpportunity(
                    key="heating",
                    title="Fűtési hőmérséklet finomhangolása",
                    annual_saving_huf=round(avoided_electricity_cost(heating_kwh)),
                    annual_saving_kwh=round(heating_kwh, 1),
                    action=f"Próbálj {body.heating_setback_c:g} °C csökkentést távollétkor és éjszaka, komfortfigyeléssel.",
                    assumption="Becslés: 1 °C csökkentés körülbelül 6% fűtési energiát takarít meg.",
                    category="heating",
                )
            )

        # Better scheduling, lower storage temperature and shorter losses can often save ~10%.
        hot_water_kwh = body.hot_water_kwh_year * 0.10
        if hot_water_kwh >= 1:
            opportunities.append(
                SavingOpportunity(
                    key="hot_water",
                    title="Villanybojler veszteségének csökkentése",
                    annual_saving_huf=round(avoided_electricity_cost(hot_water_kwh)),
                    annual_saving_kwh=round(hot_water_kwh, 1),
                    action="Időzítsd a bojlert a használathoz, ellenőrizd a hőfokot és a tartály/csövek szigetelését.",
                    assumption="Óvatos becslés: a bojler éves fogyasztásának 10%-a elkerülhető.",
                    category="water",
                )
            )

        current_shower_litres = body.shower_minutes_per_person_day * 12
        target_shower_litres = max(0.0, body.shower_minutes_per_person_day - 2) * 8
        saved_water_m3 = max(0.0, current_shower_litres - target_shower_litres) * body.household_size * 365 / 1000
        saved_water_m3 = min(saved_water_m3, body.monthly_water_m3 * 12 * 0.35)
        if saved_water_m3 >= 1:
            water_saving = saved_water_m3 * body.water_rate_huf_m3
            opportunities.append(SavingOpportunity(
                key="water", title="Rövidebb zuhany + víztakarékos fej",
                annual_saving_huf=round(water_saving), annual_saving_kwh=0,
                action="Csökkentsd két perccel a zuhanyt, és használj kb. 8 l/perces zuhanyfejet.",
                assumption="A becslést a megadott vízdíj és fogyasztás legfeljebb 35%-ára korlátozzuk.",
                category="water", investment_huf=12_000,
                payback_years=round(12_000 / water_saving, 1) if water_saving else None,
            ))

        weather_summary, solar_yield, sources = self._external_context(body)
        if body.solar_system_kwp > 0 and solar_yield:
            self_use = min(solar_yield * 0.65, body.annual_consumption_kwh)
            solar_saving = avoided_electricity_cost(self_use)
            investment = body.solar_investment_huf
            opportunities.append(SavingOpportunity(
                key="solar", title="Napelemes önfogyasztás",
                annual_saving_huf=round(solar_saving), annual_saving_kwh=round(self_use, 1),
                action="A termelés nagy részét nappali önfogyasztással használd; kérj helyszíni, hálózati ajánlatot döntés előtt.",
                assumption="PVGIS termelés, legfeljebb 65% önfogyasztás; betáplálási bevételt nem feltételez.",
                category="solar", investment_huf=investment,
                payback_years=round(investment / solar_saving, 1) if investment > 0 and solar_saving else None,
            ))

        opportunities.sort(key=lambda item: item.annual_saving_huf, reverse=True)
        # Solar offsets the same electricity as efficiency measures, so it is shown
        # as a separate investment case and is not added to the no/low-cost total.
        operational = [item for item in opportunities if item.key != "solar"]
        saving_huf = sum(item.annual_saving_huf for item in operational)
        saving_kwh = sum(item.annual_saving_kwh for item in operational)
        water_cost = body.monthly_water_m3 * body.water_rate_huf_m3 * 12
        total_spend = annual_cost + water_cost
        return HouseholdCostResponse(
            annual_cost_huf=round(annual_cost),
            monthly_average_cost_huf=round(annual_cost / 12),
            discounted_kwh=round(discounted, 1),
            above_quota_kwh=round(above, 1),
            marginal_rate_huf_kwh=round(marginal_rate, 3),
            opportunities=opportunities,
            potential_annual_saving_huf=round(saving_huf),
            potential_annual_saving_kwh=round(saving_kwh, 1),
            disclaimer=(
                "Becslés a megadott fogyasztás és számlán szereplő egységár alapján; "
                "az alapdíj és az egyedi szerződéses tételek nincsenek benne."
            ),
            total_annual_household_spend_huf=round(total_spend),
            savings_rate_percent=round(saving_huf / total_spend * 100, 1) if total_spend else 0,
            weather_summary=weather_summary,
            solar_yield_kwh_year=round(solar_yield, 1) if solar_yield else None,
            data_sources=sources,
            category_spend_huf={
                "Villamos energia": round(annual_cost), "Víz": round(water_cost),
            },
        )

    def _external_context(self, body: HouseholdCostRequest) -> tuple[str | None, float | None, list[str]]:
        summary: str | None = None
        solar_yield: float | None = None
        sources: list[str] = []
        try:
            with httpx.Client(timeout=8.0) as client:
                weather = client.get("https://api.open-meteo.com/v1/forecast", params={
                    "latitude": body.latitude, "longitude": body.longitude,
                    "daily": "temperature_2m_min,temperature_2m_max,shortwave_radiation_sum",
                    "forecast_days": 7, "timezone": "auto",
                })
                weather.raise_for_status()
                daily = weather.json()["daily"]
                low = min(daily["temperature_2m_min"])
                high = max(daily["temperature_2m_max"])
                summary = f"Következő 7 nap: {low:.0f}–{high:.0f} °C; a fűtést/hűtést ehhez érdemes időzíteni."
                sources.append("Open-Meteo (CC BY 4.0, kulcs nélkül)")
                if body.solar_system_kwp > 0:
                    pv = client.get("https://re.jrc.ec.europa.eu/api/v5_3/PVcalc", params={
                        "lat": body.latitude, "lon": body.longitude,
                        "peakpower": body.solar_system_kwp, "loss": 14,
                        "angle": 35, "aspect": 0, "outputformat": "json",
                    })
                    pv.raise_for_status()
                    solar_yield = float(pv.json()["outputs"]["totals"]["fixed"]["E_y"])
                    sources.append("European Commission JRC PVGIS 5.3")
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            if body.solar_system_kwp > 0:
                solar_yield = body.solar_system_kwp * 1050
                sources.append("PVGIS fallback: 1050 kWh/kWp/év becslés")
        return summary, solar_yield, sources
