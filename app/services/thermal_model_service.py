from __future__ import annotations


class ThermalModelService:
    """Very simple hourly RC-style temperature delta from heat loss."""

    def heat_loss_temp_delta_per_hour(
        self,
        inside_temp_c: float,
        outside_temp_c: float,
        insulation_factor: float,
    ) -> float:
        delta_t = inside_temp_c - outside_temp_c
        return delta_t * insulation_factor
