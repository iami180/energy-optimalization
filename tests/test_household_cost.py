from app.schemas.household_cost import HouseholdCostRequest
from app.services.household_cost_service import HouseholdCostService


def test_cost_uses_discounted_and_above_quota_rates() -> None:
    result = HouseholdCostService().analyze(
        HouseholdCostRequest(
            annual_consumption_kwh=3000,
            discounted_quota_kwh=2523,
            discounted_rate_huf_kwh=36,
            above_quota_rate_huf_kwh=70,
            standby_power_w=0,
        )
    )
    assert result.annual_cost_huf == 2523 * 36 + 477 * 70
    assert result.above_quota_kwh == 477
    assert result.marginal_rate_huf_kwh == 70


def test_opportunities_are_ranked_and_positive() -> None:
    result = HouseholdCostService().analyze(
        HouseholdCostRequest(
            annual_consumption_kwh=5000,
            standby_power_w=30,
            electric_heating_kwh_year=4000,
            hot_water_kwh_year=1800,
        )
    )
    assert {item.key for item in result.opportunities} == {
        "standby", "heating", "hot_water", "water"
    }
    assert result.potential_annual_saving_huf > 0
    assert result.opportunities == sorted(
        result.opportunities, key=lambda item: item.annual_saving_huf, reverse=True
    )
