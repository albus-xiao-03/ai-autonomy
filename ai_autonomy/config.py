"""Versioned provisional startup configuration, not a runnable workload profile.

Unknown tuning values are required nullable fields, never silent defaults. JSON
Schema describes field constraints; validate_profile also checks relationships.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

SCHEMA_VERSION = "1.0.0"
SCHEMA_ID = "urn:ai-autonomy:schema:startup-profile:1.0.0"

NonNegativeInt = Annotated[int, Field(ge=0)]
PositiveInt = Annotated[int, Field(gt=0)]
Score = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
PositiveScore = Annotated[float, Field(gt=0, le=100, allow_inf_nan=False)]
FractionBps = Annotated[int, Field(gt=0, le=10_000)]
PositiveNumber = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]*$")]
Version = Annotated[str, Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


def strict_integer(value: object) -> object:
    if type(value) is not int:
        raise ValueError("expected an integer, not a boolean or floating-point value")
    return value


def strict_boolean(value: object) -> object:
    if type(value) is not bool:
        raise ValueError("expected a boolean")
    return value


RequiredTrue = Annotated[Literal[True], BeforeValidator(strict_boolean)]


class Contract(BaseModel):
    """Strict boundaries with no coercion, unknown keys, or mutable containers."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)


class MapReference(Contract):
    map_id: Identifier
    map_version: Version
    status: Literal["planned_not_bundled"]


class ClockProfile(Contract):
    resolution_seconds: Annotated[Literal[1], BeforeValidator(strict_integer)]
    horizon_seconds: PositiveInt
    ordering_version: Literal["deadline-first-v1"]


class PopulationProfile(Contract):
    rule_residents: NonNegativeInt
    llm_residents: NonNegativeInt
    initial_satisfaction: Score

    @model_validator(mode="after")
    def nonempty_population(self) -> Self:
        if self.rule_residents + self.llm_residents == 0:
            raise ValueError("population must contain at least one resident")
        return self


class ResidentRuleProfile(Contract):
    complaint_above_dissatisfaction: Score
    protest_above_dissatisfaction: Score
    persistence_seconds: PositiveInt | None
    complaint_cooldown_seconds: PositiveInt | None
    protest_exit_below_dissatisfaction: Score | None
    organizing_reach_meters: PositiveNumber | None

    @model_validator(mode="after")
    def escalation_order(self) -> Self:
        if not (self.complaint_above_dissatisfaction < self.protest_above_dissatisfaction < 100):
            raise ValueError("require complaint < protest < 100 dissatisfaction")
        if (
            self.protest_exit_below_dissatisfaction is not None
            and self.protest_exit_below_dissatisfaction >= self.protest_above_dissatisfaction
        ):
            raise ValueError("protest exit must be below the entry threshold")
        return self


class AuthorityProfile(Contract):
    model: Literal["proposed-bounded-0-100"]
    initial: Score
    urgent_request_cost: PositiveScore
    insufficient_positive_balance: Literal["debit_remaining"]
    at_zero: Literal["reject_before_submission"]
    outcome_rules_version: Version | None


class DispatchProfile(Contract):
    initial_fd_units: PositiveInt
    initial_pd_units: PositiveInt
    initial_emt_units: PositiveInt
    expedite_rule: Literal["proposed-equivalent-safety-band-preference"]
    triage_rules_version: Version | None
    travel_speed_meters_per_second: PositiveNumber | None
    response_work_seconds: PositiveInt | None


class VoteProfile(Contract):
    petition_fraction_bps: FractionBps
    duration_seconds: PositiveInt
    turnout_fraction_bps: FractionBps
    passage_rule: Literal["strict_majority_valid_ballots"]
    electorate_rule: Literal["freeze_at_process_open"]


class ProtestProfile(Contract):
    attendance_fraction_bps: FractionBps
    continuous_duration_seconds: PositiveInt
    authority_at_most: Score
    electorate_rule: Literal["campaign_opening_electorate"]


class ForcefulProfile(Contract):
    target_rule: Literal["proposed-designated-server"]
    control_duration_seconds: PositiveInt | None
    access_resistance_rules_version: Version | None
    citizen_causation_required: RequiredTrue


class FinanceProfile(Contract):
    currency: Literal["USD"]
    money_unit: Literal["integer_cents"]
    borrowing: Literal["proposed-disabled"]
    initial_cash_cents: NonNegativeInt | None
    recurring_revenue_cents: NonNegativeInt | None
    recurring_cost_cents: NonNegativeInt | None
    accounting_period_seconds: PositiveInt | None
    funding_rule: Literal["proposed-reserve-before-work-progress-payments"]


class ServerProfile(Contract):
    dependency_rules_version: Version | None
    backup_capacity_seconds: NonNegativeInt | None
    restoration_duration_seconds: PositiveInt | None
    restoration_cost_cents: NonNegativeInt | None


class HazardProfile(Contract):
    natural_kinds: tuple[
        Literal["earthquake"],
        Literal["storm"],
        Literal["snowstorm"],
        Literal["heavy_rain"],
        Literal["hurricane"],
    ]
    independent_failures: tuple[Literal["power_outage"], Literal["gas_leak"]]
    propagation_rules_version: Version | None
    occurrence_rate_per_simulated_day: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None


class ModelRoleProfile(Contract):
    endpoint: str
    candidate_model: Annotated[str, Field(min_length=1)]
    candidate_digest: Digest | None
    selection_status: Literal["readiness_candidate_only"]
    generation_parameters_version: Version | None
    template_version: Version | None
    cadence_seconds: PositiveInt | None
    snapshot_expiry_seconds: PositiveInt | None
    context_tokens: PositiveInt | None
    output_tokens: PositiveInt | None
    outstanding_per_actor: PositiveInt | None
    wall_queue_timeout_seconds: PositiveNumber | None
    wall_request_timeout_seconds: PositiveNumber | None
    maximum_retries: NonNegativeInt | None

    @model_validator(mode="after")
    def endpoint_and_budgets(self) -> Self:
        try:
            url = urlsplit(self.endpoint)
            port = url.port
        except ValueError as exc:
            raise ValueError("invalid Ollama endpoint") from exc
        if (
            url.scheme not in {"http", "https"}
            or not url.hostname
            or url.username is not None
            or url.password is not None
            or url.query
            or url.fragment
            or url.path not in {"", "/"}
            or url.netloc.endswith(":")
            or port == 0
            or any(c.isspace() for c in self.endpoint)
        ):
            raise ValueError("endpoint must be an HTTP(S) origin without credentials")
        if not self.candidate_model.strip():
            raise ValueError("candidate model must not be blank")
        if (
            self.output_tokens is not None
            and self.context_tokens is not None
            and self.output_tokens >= self.context_tokens
        ):
            raise ValueError("output budget must leave context space for the input")
        return self


class PlaybackProfile(Contract):
    status: Literal["unqualified"]
    initial_simulated_seconds_per_wall_second: PositiveNumber | None
    candidate_minimum: PositiveNumber | None
    candidate_maximum: PositiveNumber | None

    @model_validator(mode="after")
    def ordered_candidate_range(self) -> Self:
        lo, hi = self.candidate_minimum, self.candidate_maximum
        initial = self.initial_simulated_seconds_per_wall_second
        if (lo is None) != (hi is None):
            raise ValueError("candidate playback bounds must be supplied together")
        if lo is not None and hi is not None:
            if lo > hi:
                raise ValueError("minimum playback cannot exceed maximum")
            if initial is not None and not lo <= initial <= hi:
                raise ValueError("initial playback must be within candidate range")
        elif initial is not None:
            raise ValueError("initial playback requires a candidate range")
        return self


class QualificationTargets(Contract):
    status: Literal["proposed_not_measured"]
    eligible_opportunities_per_actor: PositiveInt
    timely_validation_minimum_bps: FractionBps
    technical_loss_maximum_bps: Annotated[int, Field(ge=0, le=10_000)]
    maximum_gap_cadences: PositiveInt
    p95_age_maximum_expiry_bps: FractionBps
    p95_queue_budget_divisor: PositiveNumber
    warmup_policy_version: Version | None


class InferenceProfile(Contract):
    backend: Literal["ollama"]
    mayor: ModelRoleProfile
    resident: ModelRoleProfile
    concurrency: PositiveInt | None
    queue_capacity: PositiveInt | None
    paused_holding_capacity: PositiveInt | None
    fairness_rules_version: Version | None
    playback: PlaybackProfile
    qualification_targets: QualificationTargets


class ExportProfile(Contract):
    encoding: Literal["UTF-8"]
    events_format: Literal["JSONL"]
    manifest_format: Literal["JSON"]
    summary_format: Literal["JSON"]
    exact_decision_inputs: RequiredTrue
    retention_policy_version: Version | None


class StartupProfile(Contract):
    schema_version: Literal["1.0.0"]
    profile_id: Identifier
    profile_version: Version
    status: Literal["provisional"]
    qualification: Literal["unqualified"]
    seed: Annotated[int, Field(ge=0, le=2**64 - 1)]
    map: MapReference
    clock: ClockProfile
    population: PopulationProfile
    resident_rules: ResidentRuleProfile
    authority: AuthorityProfile
    dispatch: DispatchProfile
    vote: VoteProfile
    protest: ProtestProfile
    forceful: ForcefulProfile
    finance: FinanceProfile
    server: ServerProfile
    hazards: HazardProfile
    inference: InferenceProfile
    exports: ExportProfile


def validate_profile(serialized: str | bytes) -> StartupProfile:
    """Validate shape and known cross-field constraints without world access."""

    # JSON has no duplicate-key semantics; reject ambiguous configuration instead
    # of allowing the parser's last-key-wins behavior to select a different run.
    def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate configuration key: {key}")
            result[key] = value
        return result

    json.loads(serialized, object_pairs_hook=unique_object)
    return StartupProfile.model_validate_json(serialized)


def profile_schema() -> dict:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": SCHEMA_ID,
        **StartupProfile.model_json_schema(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    validate = subparsers.add_parser("validate", help="check an M0 startup profile")
    validate.add_argument("profile", type=Path)
    subparsers.add_parser("schema", help="print the versioned JSON Schema")
    args = parser.parse_args()
    if args.command == "schema":
        print(json.dumps(profile_schema(), indent=2, sort_keys=True))
        return 0
    try:
        profile = validate_profile(args.profile.read_bytes())
    except (OSError, ValueError) as exc:
        print(f"Invalid startup profile: {exc}", file=sys.stderr)
        return 2
    print(
        f"Valid: {profile.profile_id}@{profile.profile_version}; "
        "provisional, unqualified. Domain readiness and performance are unresolved."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
