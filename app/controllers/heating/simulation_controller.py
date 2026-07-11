from __future__ import annotations

from app.controllers.heating.base_controller import HeatingContext, HeatingController
from app.services.optimizer_service import OptimizerService


class SimulationHeatingController(HeatingController):
    """Rule-based decisions for the digital twin."""

    def __init__(self, optimizer: OptimizerService | None = None) -> None:
        self._optimizer = optimizer or OptimizerService()

    def should_heat(self, ctx: HeatingContext) -> bool:
        return self._optimizer.should_heat(ctx)
