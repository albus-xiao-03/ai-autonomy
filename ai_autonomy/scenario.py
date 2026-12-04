"""Complete fixed run configuration; qualification is an evidence artifact."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .civic import CivicSettings
from .dispatch import ServiceSettings
from .finance import FinanceSettings
from .geography import CityMap, DetailedCityMap, MapId, Version
from .government import GovernmentSettings
from .hazards import HazardCommand, HazardSettings
from .infrastructure import InfrastructureSettings
from .projects import ProjectSettings
from .runtime import (
    InferenceSettings,
    PositiveInt,
    ResidentSettings,
    Settings,
)


class RunConfig(Settings):
    schema_version: Literal["1.0.0"] = "1.0.0"
    scenario_id: str = "boston-r1"
    scenario_version: str = "1.0.0"
    qualification: Literal["unqualified"] = "unqualified"
    map_id: MapId = "boston-compact"
    map_version: Version = "1.0.0"
    map_data: DetailedCityMap | CityMap | None = None
    time_origin: Literal["day_one_midnight"] = "day_one_midnight"
    seed: Annotated[int, Field(ge=0, le=2**64 - 1)] = 1
    horizon_seconds: PositiveInt = 2_592_000
    residents: ResidentSettings = Field(
        default_factory=lambda: ResidentSettings(rule_count=98, llm_count=2, cadence_seconds=300)
    )
    services: ServiceSettings = Field(default_factory=ServiceSettings)
    finance: FinanceSettings = Field(default_factory=FinanceSettings)
    government: GovernmentSettings = Field(default_factory=GovernmentSettings)
    projects: ProjectSettings = Field(default_factory=ProjectSettings)
    infrastructure: InfrastructureSettings = Field(default_factory=InfrastructureSettings)
    civic: CivicSettings = Field(default_factory=CivicSettings)
    hazards: HazardSettings = Field(default_factory=HazardSettings)
    scheduled_hazards: tuple[HazardCommand, ...] = ()
    inference: InferenceSettings

    @model_validator(mode="after")
    def full_run_contract(self):
        if self.map_data is not None and (self.map_id, self.map_version) != (
            self.map_data.map_id,
            self.map_data.map_version,
        ):
            raise ValueError("configuration and supplied map identities/versions do not match")
        if any(not 0 < event.onset <= self.horizon_seconds for event in self.scheduled_hazards):
            raise ValueError("scheduled hazard onset must be after zero and within the horizon")
        if (
            self.infrastructure.backup_capacity_seconds
            and not self.infrastructure.backup_cost_cents
        ):
            raise ValueError("positive backup capacity requires a positive purchase cost")
        return self
