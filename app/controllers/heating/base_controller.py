from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.models.house import House


@dataclass
class HeatingContext:
    hour: int
    inside_temp_c: float
    outside_temps_c: list[float]
    prices: list[float]
    house: House


class HeatingController(ABC):
    """Strategy interface for deciding whether heating should run this hour."""

    @abstractmethod
    def should_heat(self, ctx: HeatingContext) -> bool:
        raise NotImplementedError
