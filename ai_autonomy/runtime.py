"""Versioned, immutable runtime settings resolved at their component gates.

The original M0 provisional profile remains a historical design artifact. These
settings are explicit development choices; workload qualification is separate.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

PositiveInt = Annotated[int, Field(gt=0)]
NonNegativeInt = Annotated[int, Field(ge=0)]
PositiveFloat = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Score = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)


class ResidentSettings(Settings):
    rule_count: NonNegativeInt = 50
    llm_count: NonNegativeInt = 50
    initial_satisfaction: Score = 70.0
    complaint_threshold: Score = 40.0
    protest_threshold: Score = 70.0
    exit_threshold: Score = 55.0
    persistence_seconds: PositiveInt = 180
    complaint_cooldown_seconds: PositiveInt = 600
    cadence_seconds: PositiveInt = 60
    walk_meters_per_second: PositiveFloat = 1.4
    organizing_radius_meters: PositiveFloat = 180.0
    income_cents: NonNegativeInt = 20_000
    initial_cash_cents: NonNegativeInt = 100_000
    income_period_seconds: PositiveInt = 86_400
    living_cost_cents: NonNegativeInt = 10_000

    @model_validator(mode="after")
    def coherent_rules(self) -> Self:
        if self.rule_count + self.llm_count <= 0:
            raise ValueError("resident population must be nonempty")
        if not self.complaint_threshold < self.protest_threshold < 100:
            raise ValueError("require complaint threshold < protest threshold <100")
        if self.exit_threshold >= self.protest_threshold:
            raise ValueError("protest exit threshold must be below entry threshold")
        return self


class ResidentScenario(Settings):
    schema_version: Literal["1.0.0"] = "1.0.0"
    scenario_id: Literal["boston-resident-development"] = "boston-resident-development"
    scenario_version: Literal["0.3.0"] = "0.3.0"
    qualification: Literal["unqualified"] = "unqualified"
    map_id: Literal["boston-compact"] = "boston-compact"
    map_version: Literal["1.0.0"] = "1.0.0"
    seed: Annotated[int, Field(ge=0, le=2**64 - 1)] = 1
    horizon_seconds: PositiveInt = 2_592_000
    residents: ResidentSettings = Field(default_factory=ResidentSettings)


class InferenceRoleSettings(Settings):
    endpoint: str
    model: Annotated[str, Field(min_length=1)]
    model_digest: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    cadence_seconds: PositiveInt
    expiry_seconds: PositiveInt
    context_tokens: PositiveInt
    output_tokens: PositiveInt
    wall_queue_timeout_seconds: PositiveFloat
    wall_request_timeout_seconds: PositiveFloat
    maximum_retries: NonNegativeInt
    temperature: Annotated[float, Field(ge=0, le=2, allow_inf_nan=False)]
    threads: PositiveInt | None = None
    template_version: Literal["1.0.0"] = "1.0.0"

    @model_validator(mode="after")
    def transport_and_budgets(self) -> Self:
        from urllib.parse import urlsplit

        try:
            origin = urlsplit(self.endpoint)
            port = origin.port
        except ValueError as exc:
            raise ValueError("invalid inference endpoint") from exc
        if (
            origin.scheme not in {"http", "https"}
            or not origin.hostname
            or origin.username is not None
            or origin.password is not None
            or origin.query
            or origin.fragment
            or origin.path not in {"", "/"}
            or origin.netloc.endswith(":")
            or port == 0
            or any(character.isspace() for character in self.endpoint)
        ):
            raise ValueError("inference endpoint must be an HTTP(S) origin without credentials")
        if not self.model.strip():
            raise ValueError("model name must not be blank")
        if self.output_tokens >= self.context_tokens:
            raise ValueError("output tokens must leave space for input context")
        return self


class InferenceSettings(Settings):
    profile_id: Annotated[str, Field(min_length=1)]
    profile_version: Annotated[str, Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")]
    qualification: Literal["unqualified"] = "unqualified"
    mayor: InferenceRoleSettings
    resident: InferenceRoleSettings
    concurrency: PositiveInt
    queue_capacity: PositiveInt
    holding_capacity: PositiveInt
    outstanding_per_actor: Annotated[int, Field(ge=1, le=1)] = 1
    playback_min: PositiveFloat
    playback_max: PositiveFloat
    initial_playback: PositiveFloat
    observation_limit: PositiveInt
    memory_limit: NonNegativeInt

    @model_validator(mode="after")
    def coherent_envelope(self) -> Self:
        if not self.playback_min <= self.initial_playback <= self.playback_max:
            raise ValueError("require playback_min <= initial_playback <= playback_max")
        if self.holding_capacity < self.concurrency:
            raise ValueError("holding capacity must accommodate every in-flight response")
        return self
