from __future__ import annotations

from pydantic import BaseModel, Field


class House(BaseModel):
    """Physical and comfort parameters for the dwelling."""

    floor_area_m2: float = Field(
        default=90.0,
        gt=0,
        description="Usable heated floor area",
    )
    ceiling_height_m: float = Field(default=2.7, gt=0)
    insulation_level: int = Field(
        default=3,
        ge=1,
        le=5,
        description="1=weak ... 5=strong envelope",
    )
    heating_system_type: str = Field(
        default="electric_radiator",
        description="Label only in MVP; behaviour via thermal params",
    )
    target_inside_temp_c: float = Field(default=21.0, ge=10, le=28)
    initial_inside_temp_c: float = Field(default=20.5, ge=5, le=30)

    # Thermal behaviour (tunable for demo)
    heating_temp_gain_per_hour_c: float = Field(
        default=1.2,
        gt=0,
        description="Indoor temperature rise per hour when heating is fully on",
    )
    heating_energy_kwh_per_hour: float = Field(
        default=3.5,
        gt=0,
        description="Electrical energy draw while heating is on",
    )

    def insulation_factor(self) -> float:
        """Higher level → lower heat loss coefficient."""
        base = 0.12
        return base / self.insulation_level
