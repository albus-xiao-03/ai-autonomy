"""Complete fixed run configuration; qualification is an evidence artifact."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .civic import CivicSettings
from .dispatch import ServiceSettings
from .finance import FinanceSettings
from .geography import CityMap, MapId, Version
from .government import GovernmentSettings
from .hazards import HazardCommand, HazardSettings
from .infrastructure import InfrastructureSettings
from .projects import ProjectSettings
from .runtime import (
    InferenceRoleSettings,
    InferenceSettings,
    PositiveInt,
    ResidentSettings,
    Settings,
)


def candidate_inference() -> InferenceSettings:
    role = InferenceRoleSettings(
        endpoint="http://127.0.0.1:11434",
        model="qwen3:0.6b",
        model_digest="7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435",
        cadence_seconds=120,
        expiry_seconds=360,
        context_tokens=16384,
        output_tokens=192,
        wall_queue_timeout_seconds=120.0,
        wall_request_timeout_seconds=60.0,
        maximum_retries=0,
        temperature=0.0,
        threads=8,
    )
    return InferenceSettings(
        profile_id="boston-cpu-integrated-98r2l",
        profile_version="0.10.3",
        mayor=role.model_copy(update={"output_tokens": 384}),
        resident=role,
        concurrency=1,
        queue_capacity=8,
        holding_capacity=8,
        playback_min=1.0,
        playback_max=2.0,
        initial_playback=1.0,
        observation_limit=2,
        memory_limit=0,
    )


class RunConfig(Settings):
    schema_version: Literal["1.0.0"] = "1.0.0"
    scenario_id: str = "boston-r1"
    scenario_version: str = "1.0.0"
    qualification: Literal["unqualified"] = "unqualified"
    map_id: MapId = "boston-compact"
    map_version: Version = "1.0.0"
    map_data: CityMap | None = None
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
    inference: InferenceSettings = Field(default_factory=candidate_inference)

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
