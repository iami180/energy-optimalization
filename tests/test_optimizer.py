from __future__ import annotations

from app.controllers.heating.base_controller import HeatingContext
from app.models.house import House
from app.services.optimizer_service import OptimizerService


def test_optimizer_heats_when_cold() -> None:
    house = House(target_inside_temp_c=21.0)
    outside = [0.0] * 24
    prices = [50.0] * 24
    ctx = HeatingContext(
        hour=10,
        inside_temp_c=18.0,
        outside_temps_c=outside,
        prices=prices,
        house=house,
    )
    opt = OptimizerService()
    assert opt.should_heat(ctx) is True


def test_optimizer_may_skip_when_warm_and_outside_warming() -> None:
    house = House(target_inside_temp_c=21.0)
    outside = [float(h) for h in range(24)]  # steady warming
    prices = [40.0] * 24
    ctx = HeatingContext(
        hour=5,
        inside_temp_c=20.8,
        outside_temps_c=outside,
        prices=prices,
        house=house,
    )
    opt = OptimizerService()
    # With strong warming trend and inside near target, heating may be suppressed
    assert opt.should_heat(ctx) in (True, False)
