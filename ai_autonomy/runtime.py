"""Versioned, immutable runtime settings resolved at their component gates.

The original M0 provisional profile remains a historical design artifact. These
settings are explicit development choices; workload qualification is separate.
"""

from __future__ import annotations

from ipaddress import IPv6Address
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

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
    initial_health: Annotated[float, Field(gt=0, le=100)] = 100.0
    initial_hunger: Score = 20.0
    initial_fatigue: Score = 20.0
    initial_activity: Literal["rest", "work", "shop"] = "rest"
    home_assignment: Literal["map_order_round_robin", "listed_round_robin"] = (
        "map_order_round_robin"
    )
    home_ids: tuple[str, ...] = ()
    preference_choices: Annotated[
        tuple[Literal["vote", "protest", "force"], ...], Field(min_length=1)
    ] = ("vote", "protest", "force")
    preference_rng_stream: Annotated[str, Field(min_length=1)] = "residents.preference.v1"
    daily_incident_interval_seconds: PositiveInt = 86_400
    daily_incident_probability: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] = 0.7
    daily_incident_residents_per_case: PositiveInt = 10
    first_tick_seconds: PositiveInt = 1
    tick_offsets: Literal["evenly_spaced_in_population_order"] = "evenly_spaced_in_population_order"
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
        if bool(self.home_ids) != (self.home_assignment == "listed_round_robin"):
            raise ValueError(
                "listed_round_robin requires home_ids; map_order_round_robin uses the map"
            )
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


def canonical_origin(endpoint: str) -> str:
    try:
        origin = urlsplit(endpoint)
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
        or any(character.isspace() for character in endpoint)
    ):
        raise ValueError("inference endpoint must be an HTTP(S) origin without credentials")
    host = origin.hostname.encode("idna").decode("ascii").lower()
    if ":" in host:
        host = f"[{IPv6Address(host).compressed}]"
    default = 443 if origin.scheme == "https" else 80
    return f"{origin.scheme}://{host}:{port or default}"


class EndpointPool(Settings):
    origins: Annotated[tuple[str, ...], Field(min_length=1)]
    concurrency: PositiveInt


class InferenceRoleSettings(Settings):
    endpoint: str
    model: Annotated[str, Field(min_length=1)]
    model_digest: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    model_aliases: tuple[str, ...]
    backend_seed: Annotated[int, Field(ge=0, le=2**31 - 1)]
    keep_alive: Annotated[str, Field(pattern=r"^(?:0|-1|[1-9][0-9]*(?:ms|s|m|h))$")]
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
        canonical_origin(self.endpoint)
        if len(set(self.model_aliases)) != len(self.model_aliases) or any(
            not name.strip() or name == self.model for name in self.model_aliases
        ):
            raise ValueError("model_aliases must contain distinct, nonblank alternative names")
        if not self.model.strip():
            raise ValueError("model name must not be blank")
        if self.output_tokens >= self.context_tokens:
            raise ValueError("output tokens must leave space for input context")
        return self


class InferenceSettings(Settings):
    endpoint_pools: dict[str, EndpointPool]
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
        origins = self.pool_membership()
        for role in ("resident", "mayor"):
            if canonical_origin(getattr(self, role).endpoint) not in origins:
                raise ValueError(f"{role}.endpoint must belong to a configured endpoint pool")
        if not self.playback_min <= self.initial_playback <= self.playback_max:
            raise ValueError("require playback_min <= initial_playback <= playback_max")
        if self.holding_capacity < self.concurrency:
            raise ValueError("holding capacity must accommodate every in-flight response")
        return self

    def pool_membership(self) -> dict[str, str]:
        membership = {}
        for name, pool in self.endpoint_pools.items():
            if not name.strip():
                raise ValueError("endpoint pool name must not be blank")
            for endpoint in pool.origins:
                origin = canonical_origin(endpoint)
                if origin in membership:
                    raise ValueError(f"endpoint_pools.{name}: duplicate origin {origin}")
                membership[origin] = name
        return membership
