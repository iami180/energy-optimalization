from __future__ import annotations

from app.controllers.heating.base_controller import HeatingContext, HeatingController


class ShellyHeatingController(HeatingController):
    """Hardware placeholder: would call Shelly relay/cloud API."""

    def should_heat(self, ctx: HeatingContext) -> bool:
        raise NotImplementedError("Shelly integration is not wired in MVP")
