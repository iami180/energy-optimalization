from __future__ import annotations

from app.controllers.heating.base_controller import HeatingContext, HeatingController


class RaspberryHeatingController(HeatingController):
    """Hardware placeholder: would toggle GPIO / local daemon."""

    def should_heat(self, ctx: HeatingContext) -> bool:
        raise NotImplementedError("Raspberry GPIO integration is not wired in MVP")
