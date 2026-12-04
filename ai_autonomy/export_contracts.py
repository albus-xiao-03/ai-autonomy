"""Versioned models for offline analysis bundles."""

from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    TypeAdapter,
    create_model,
    model_validator,
)

from .actions import ActionProposal
from .hook_evidence import INFER, BindingIdentity, HookOutcome
from .observations import ObservationProvenance

Sha256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class ExportFailure(RuntimeError):
    """An incomplete, inconsistent or unwritable export cannot claim completion."""


class ExportContract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)


class ExportFile(ExportContract):
    path: str
    bytes: Annotated[int, Field(ge=0)]
    sha256: Sha256


class ExportManifest(ExportContract):
    schema_version: Literal["1.0.0"]
    record_type: Literal["analysis_export_manifest"]
    run_id: str
    complete: bool
    source_last_commit_digest: Sha256
    source_summary_digest: Sha256
    includes_raw_prompts: bool
    exact_decision_reconstruction_available: bool
    complete_replay_records_available: bool
    reconstruction_limitations: list[str]
    files: list[ExportFile]
    counts: dict[str, int]


class TrainingDecision(ExportContract):
    schema_version: Literal["1.0.0"]
    record_type: Literal["training_decision"]
    run_id: str
    actor_id: str
    role: Literal["mayor", "resident"]
    decision_id: str
    snapshot_id: str
    snapshot_event_id: str
    created_at: Annotated[int, Field(ge=0)]
    expires_at: Annotated[int, Field(ge=0)]
    input_digest: Sha256
    input_json: str | None
    provenance: list[dict[str, JsonValue]]
    model_attempts: list[dict[str, JsonValue]]
    rule_selection: dict[str, JsonValue] | None
    validation_events: list[dict[str, JsonValue]]
    later_outcomes: dict[str, JsonValue]
    raw_prompts_omitted: bool


class EntityHistory(ExportContract):
    schema_version: Literal["1.0.0"]
    record_type: Literal["entity_history"]
    run_id: str
    entity_id: str
    final_record: dict[str, JsonValue]
    event_ids: list[str]
    first_referenced_at: int | None
    last_referenced_at: int | None


Count = Annotated[int, Field(ge=0)]
Role = Literal["mayor", "resident"]


class ExportLink(ExportContract):
    source: str
    relation: Literal["references_entity", "caused_by", "correlated_with"]
    target: str


class EventLabel(ExportContract):
    event_id: str
    sim_time: Count
    phase: Count
    event_type: str
    classification: Literal["truth", "observation", "hypothesis", "operator_input", "analysis"]
    entity_refs: list[str]
    causal_refs: list[str]
    correlation_id: str | None
    payload: dict[str, JsonValue]


class RuleSelection(ExportContract):
    rule_version: str
    rule_id: str
    snapshot_id: str
    input_digest: Sha256
    proposal: ActionProposal


class AcceptedDisposition(ExportContract):
    accepted: Literal[True]
    action_type: str


class RejectedDisposition(ExportContract):
    accepted: Literal[False]
    reason: str
    detail: str


class AcceptedAction(AcceptedDisposition):
    proposal: ActionProposal


class RejectedAction(RejectedDisposition):
    # Admission may reject before the registry supplies a detailed explanation.
    detail: str = ""
    proposal: ActionProposal


class PriorAction(ExportContract):
    digest: Sha256
    disposition: AcceptedDisposition | RejectedDisposition


class RepeatedAction(ExportContract):
    reason: Literal["duplicate", "identity_conflict"]
    prior: PriorAction


class RowContracts(ExportContract):
    training_decision: Literal["2.0.0"]
    entity_history: Literal["1.0.0"]
    analysis_summary: Literal["2.0.0"]
    inference_participation: Literal["2.0.0"]
    hook_outcome: Literal["1.0.0"]


class ExportManifestV2(ExportManifest):
    schema_version: Literal["2.0.0"]
    contracts: RowContracts


class OmittedOutcome(HookOutcome):
    effective_json: None

    @model_validator(mode="after")
    def consistent(self):
        if (self.binding is None) != (self.disposition == "unbound_raw"):
            raise ValueError("binding differs from disposition")
        if (self.disposition in INFER) != (self.effective_digest is not None):
            raise ValueError("effective digest differs from disposition")
        if self.disposition.endswith("_raw") and self.raw_digest != self.effective_digest:
            raise ValueError("pass-through input digest differs")
        if self.failure is not None or self.disposition == "failed":
            raise ValueError("fatal opportunity in finalized export")
        return self


class AttemptIdentity(ExportContract):
    actor_id: str
    snapshot_id: str
    decision_id: str
    opportunity_id: str
    effective_digest: Sha256


class Response(AttemptIdentity):
    kind: Literal["response"]
    request_id: str
    attempt: Count
    wall_inference: float
    wall_time: str
    raw_response: str
    prompt_tokens: int | None
    output_tokens: int | None


class SentMessage(ExportContract):
    role: Literal["system", "user"]
    content: str


class Attempt(AttemptIdentity):
    attempt: Count
    request_id: str
    prompt_digest: Sha256
    model: str
    model_digest: str
    options: dict[str, int | float | bool]
    prompt_event_id: str
    response_event_ids: list[str]
    responses: list[Response]


class FullAttempt(Attempt):
    messages: list[SentMessage]


class OmittedAttempt(Attempt):
    messages: None


class AttemptResult(ExportContract):
    attempt: int
    wall_started: float
    wall_queue_wait: float
    wall_inference: float | None
    outcome: str | None


class RequestResult(ExportContract):
    request_id: str
    opportunity_id: str
    actor_id: str
    role: Role
    snapshot_id: str
    decision_id: str
    created_at: int
    expires_at: int
    server_epoch: int | None
    status: str
    hook_disposition: Literal["unbound_raw", "bound_raw", "transformed"]
    effective_digest: Sha256
    attempts: list[AttemptResult]
    completed_responses: Count
    timely_validation: bool
    technical_loss: bool
    cancellation_cause: str | None
    fallback_cause: str | None
    received_at: int | None
    validated_at: int | None
    committed_at: int | None
    receipt_wall_time: str | None
    model_action: str | None = None
    domain_reason: str | None = None
    queued_wall_elapsed: float | None = None
    prompt_digest: Sha256 | None = None
    finished_at: int | None = None


class LaterOutcomes(ExportContract):
    classification: Literal["privileged_later_analysis_not_actor_input"]
    link_semantics: str
    event_labels: list[dict[str, JsonValue]]
    decision_owned_final_entities: list[dict[str, JsonValue]]
    inference_disposition: RequestResult | None
    terminal_reason: str
    terminal_evidence: list[JsonValue]


class DecisionV2(TrainingDecision):
    schema_version: Literal["2.0.0"]
    provenance: list[ObservationProvenance]
    later_outcomes: LaterOutcomes


class FullDecision(DecisionV2):
    input_json: str
    hook_outcome: HookOutcome | None
    model_attempts: list[FullAttempt]
    raw_prompts_omitted: Literal[False]


class OmittedDecision(DecisionV2):
    input_json: None
    hook_outcome: OmittedOutcome | None
    model_attempts: list[OmittedAttempt]
    raw_prompts_omitted: Literal[True]


decision_v2 = TypeAdapter(
    Annotated[FullDecision | OmittedDecision, Field(discriminator="raw_prompts_omitted")]
)


class Rate(ExportContract):
    numerator: Count
    denominator: Count
    denominator_name: str
    rate: float | None


class Distribution(ExportContract):
    count: Count
    median: float | None
    p95: float | None
    maximum: float | None


def _named_fields(name, fields, item_type, base=ExportContract):
    return create_model(name, __base__=base, **{key: (item_type, ...) for key in fields.split()})


CountsV1 = _named_fields(
    "CountsV1",
    "opportunities eligible world_unavailable busy overload_rejected admitted started attempts "
    "completed_responses raw_attempt_responses timely_validation accepted_effectful accepted_no_action "
    "domain_rejected technical_loss technical_expiry pending",
    Count,
)
Rates = _named_fields(
    "Rates",
    "timely_validation technical_loss admitted started completed accepted_effectful "
    "accepted_no_action domain_rejected",
    Rate,
)
WallTimes = _named_fields("WallTimes", "queue_wait inference commit_wait", Distribution)
SimulatedAges = _named_fields("SimulatedAges", "receipt validation commit", Distribution)


class GroupV1(ExportContract):
    counts: CountsV1
    rates: Rates
    cancellation_by_cause: dict[str, Count]
    fallback_by_cause: dict[str, Count]
    wall_seconds: WallTimes
    simulated_age_seconds: SimulatedAges
    maximum_gap_seconds: Count
    maximum_gap_cadences: float


class OpportunityV1(ExportContract):
    opportunity_id: str
    request_id: str | None
    disposition: str


class ReportWindow(ExportContract):
    start_inclusive: int | None
    end_exclusive: int | None
    outcomes_observed_until: int


class ParticipationV1(ExportContract):
    schema_version: Literal["1.0.0"]
    record_type: Literal["inference_participation"]
    profile_id: str
    profile_version: str
    qualification: str
    sim_time: Count
    degraded: bool
    actors: dict[str, GroupV1]
    actor_roles: dict[str, Role]
    roles: dict[Role, GroupV1]
    latency_percentile: Literal["nearest-rank"]
    window: ReportWindow
    wall_commit_source: str
    opportunity_links: list[OpportunityV1]


class AnalysisSummaryV1(ExportContract):
    schema_version: Literal["1.0.0"]
    record_type: Literal["analysis_summary"]
    run_id: str
    sim_time: Count
    terminal_reason: str
    terminal_evidence: list[JsonValue]
    final_state_digest: Sha256
    reference_closure_verified: Literal[True]
    inference: ParticipationV1 | None


class GroupV2(GroupV1):
    counts: _named_fields("CountsV2", "hook_evaluations hook_skips hook_failures", Count, CountsV1)


class OpportunityV2(OpportunityV1):
    actor_id: str
    role: Role
    at: Count
    eligible: bool
    hook_disposition: Literal["unbound_raw", "bound_raw", "transformed", "skipped", "failed"] | None


class ParticipationV2(ParticipationV1):
    schema_version: Literal["2.0.0"]
    actors: dict[str, GroupV2]
    roles: dict[Role, GroupV2]
    opportunity_links: list[OpportunityV2]


class AnalysisSummaryV2(AnalysisSummaryV1):
    schema_version: Literal["2.0.0"]
    inference: ParticipationV2


CONTRACT_VERSIONS = {
    "training_decision": "2.0.0",
    "entity_history": "1.0.0",
    "analysis_summary": "2.0.0",
    "hook_outcome": "1.0.0",
    "inference_participation": "2.0.0",
}


def export_schemas(version="2.0.0") -> dict[str, dict]:
    entity = {"entity-history-v1.schema.json": EntityHistory.model_json_schema()}
    if version == "1.0.0":
        return {
            **entity,
            "export-manifest-v1.schema.json": ExportManifest.model_json_schema(),
            "training-decision-v1.schema.json": TrainingDecision.model_json_schema(),
        }
    if version == "2.0.0":
        return {
            **entity,
            "export-manifest-v2.schema.json": ExportManifestV2.model_json_schema(),
            "training-decision-v2.schema.json": decision_v2.json_schema(),
            "analysis-summary-v2.schema.json": AnalysisSummaryV2.model_json_schema(),
            "hook-outcome-v1.schema.json": HookOutcome.model_json_schema(),
        }
    if version == "3.0.0":
        return {
            **entity,
            "export-manifest-v3.schema.json": ExportManifestV3.model_json_schema(),
            "training-decision-v3.schema.json": decision_v3.json_schema(),
            "analysis-summary-v2.schema.json": AnalysisSummaryV2.model_json_schema(),
            "hook-outcome-v1.schema.json": HookOutcome.model_json_schema(),
        }
    raise ValueError("unsupported export version")


class ModelVerification(ExportContract):
    status: Literal["verified", "unprobed"]
    endpoint: str
    model: str
    digest: Sha256
    catalog: dict[str, Sha256]


class RoleInput(ExportContract):
    reference: str
    sha256: Sha256
    endpoint: str
    model: str
    model_digest: Sha256
    verification: ModelVerification


class MapInput(ExportContract):
    reference: str
    sha256: Sha256
    map_id: str
    map_version: str
    frame: str


class CommittedInputs(ExportContract):
    schema_version: Literal["1.0.0"]
    toml_sha256: Sha256
    revision_sha256: Sha256
    configuration_sha256: Sha256
    map: MapInput
    roles: dict[Role, RoleInput]
    engine_build: Sha256
    observation_filter: BindingIdentity | None


class FrozenContracts(RowContracts):
    training_decision: Literal["3.0.0"]
    run_inputs: Literal["1.0.0"]


class ExportManifestV3(ExportManifestV2):
    schema_version: Literal["3.0.0"]
    contracts: FrozenContracts
    run_inputs: CommittedInputs
    initialization_commit_digest: Sha256


class Provider(ExportContract):
    status: Literal["exact", "alias", "missing", "malformed", "mismatch", "unavailable"]
    reported_model: str | None


class RecordedResponse(Response):
    provider: Provider


class BoundAttempt(Attempt):
    endpoint: str
    pool: str
    body_sha256: Sha256
    instruction_sha256: Sha256
    responses: list[RecordedResponse]


class FullBoundAttempt(BoundAttempt):
    messages: list[SentMessage]


class OmittedBoundAttempt(BoundAttempt):
    messages: None


class RecordedAttemptResult(AttemptResult):
    provider: Provider | None = None
    transport_cause: str | None = None


class RecordedRequestResult(RequestResult):
    attempts: list[RecordedAttemptResult]


class BoundOutcomes(LaterOutcomes):
    inference_disposition: RecordedRequestResult | None


class FullBoundDecision(FullDecision):
    schema_version: Literal["3.0.0"]
    model_attempts: list[FullBoundAttempt]
    later_outcomes: BoundOutcomes


class OmittedBoundDecision(OmittedDecision):
    schema_version: Literal["3.0.0"]
    model_attempts: list[OmittedBoundAttempt]
    later_outcomes: BoundOutcomes


decision_v3 = TypeAdapter(
    Annotated[FullBoundDecision | OmittedBoundDecision, Field(discriminator="raw_prompts_omitted")]
)
