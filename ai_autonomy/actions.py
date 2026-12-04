"""Strict actor proposal boundaries and commit-time capability validation.

Only trusted domain modules register actions. This registry never mutates world
state, executes model text, or exposes dispatch's internal assignment capability.
The engine owns request deduplication, transaction publication and audit writes.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    ValidationError,
    field_validator,
    model_validator,
)

Reference = Annotated[str, Field(min_length=1, max_length=256)]
Timestamp = Annotated[int, Field(ge=0)]


def _canonical(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON object key in action proposal")
        obj[key] = value
    return obj


def _check_finite(value: JsonValue) -> None:
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("action parameters require finite JSON numbers")
    if isinstance(value, dict):
        for item in value.values():
            _check_finite(item)
    if isinstance(value, list):
        for item in value:
            _check_finite(item)


class ActionParameters(BaseModel):
    """Base for every domain's closed, strict parameter object."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)


class NoActionParameters(ActionParameters):
    """A deliberate no-action has no invented fallback payload."""


def register_no_action(registry):
    def no_action(tx, proposal, parameters):
        if proposal.targets:
            raise ActionRejected("unexpected_target", "no_action requires empty targets")
        tx.emit(
            "decision.no_action",
            {"deliberate": True},
            source=proposal.actor_id,
            correlation_id=proposal.decision_id,
        )

    registry.register("no_action", {"resident", "mayor"}, NoActionParameters, no_action)


class ActionProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)

    schema_version: Literal["1.0.0"]
    actor_id: Reference
    action_type: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.]*$", max_length=128)]
    request_id: Reference
    snapshot_id: Reference
    decision_id: Reference
    targets: tuple[Reference, ...]
    parameters: dict[str, JsonValue]
    created_at: Timestamp
    expires_at: Timestamp

    @field_validator("actor_id", "request_id", "snapshot_id", "decision_id")
    @classmethod
    def unambiguous_reference(cls, value: str) -> str:
        if value != value.strip():
            raise ValueError("references must not have leading or trailing whitespace")
        return value

    @field_validator("targets")
    @classmethod
    def unique_targets(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(value) != len(set(value)):
            raise ValueError("duplicate action target")
        if any(item != item.strip() for item in value):
            raise ValueError("target references must not have leading or trailing whitespace")
        return value

    @field_validator("parameters")
    @classmethod
    def finite_parameters(cls, value: dict[str, JsonValue]) -> dict[str, JsonValue]:
        _check_finite(value)
        return value

    @model_validator(mode="after")
    def positive_decision_window(self) -> Self:
        if self.expires_at <= self.created_at:
            raise ValueError("expires_at must be strictly after created_at")
        return self

    @classmethod
    def model_validate_json(cls, json_data: str | bytes | bytearray, **kwargs: Any) -> Self:
        # Reject ambiguous envelopes before Pydantic's JSON parser can silently
        # select the last occurrence of a key, including nested parameter keys.
        json.loads(json_data, object_pairs_hook=_unique_object)
        return super().model_validate_json(json_data, **kwargs)

    def semantic_digest(self) -> str:
        """Digest the entire envelope; retries cannot change snapshot or window."""
        return hashlib.sha256(_canonical(self.model_dump(mode="json")).encode()).hexdigest()

    def identity_key(self) -> str:
        """JSON-safe actor/request identity; the owning WorldState scopes the run."""
        return _canonical([self.actor_id, self.request_id])


class ActionRejected(ValueError):
    """A no-effect disposition suitable for an engine validation audit record."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def admission_error(proposal, state):
    """Check simulator-owned identities before reserving an action ledger entry."""
    run_id = getattr(state, "run_id", None)
    if run_id is None:
        return None
    data = state.data.get("inference", {})
    if proposal.snapshot_id in data.get("skipped_snapshots", {}):
        return "hook_skipped"
    return request_admission_error(proposal, run_id, data.get("requests", {}))


def request_admission_error(proposal, run_id, requests):
    """Resolve allocator-owned request IDs against their admitted decision."""
    prefix = f"{run_id}/inference_request/"
    if proposal.request_id.startswith(prefix):
        ordinal = proposal.request_id[len(prefix) :]
        if ordinal.isascii() and ordinal.isdecimal() and not ordinal.startswith("0"):
            request = requests.get(proposal.request_id)
            if request is None:
                return "inference_request_unissued"
            if any(
                request[key] != getattr(proposal, key)
                for key in ("actor_id", "decision_id", "snapshot_id")
            ):
                return "inference_admission_mismatch"
    return None


@dataclass(frozen=True)
class RegisteredAction:
    name: str
    roles: frozenset[str]
    parameters: type[BaseModel]
    handler: Callable[[Any, ActionProposal, BaseModel], None]


class ActionRegistry:
    """Allowlisted actor actions; callers still require the engine transaction."""

    def __init__(self) -> None:
        self._actions: dict[str, RegisteredAction] = {}

    def register(
        self,
        name: str,
        roles: set[str] | frozenset[str],
        parameters: type[BaseModel],
        handler: Callable[[Any, ActionProposal, BaseModel], None],
    ) -> RegisteredAction:
        if name in self._actions:
            raise ValueError(f"action already registered: {name}")
        if not roles or not set(roles) <= {"resident", "mayor"}:
            raise ValueError("public actor actions must belong to resident and/or mayor roles")
        if not issubclass(parameters, BaseModel):
            raise TypeError("action parameters must have a Pydantic schema")
        if parameters.model_config.get("extra") != "forbid":
            raise ValueError("action parameter schema must forbid extra fields")
        if parameters.model_config.get("strict") is not True:
            raise ValueError("action parameter schema must use strict validation")
        if not callable(handler):
            raise TypeError("action handler must be callable")
        # Use the proposal schema's action-name constraint without accepting an
        # arbitrary callable or permission definition from external input.
        if not name or len(name) > 128 or not name[0].islower():
            raise ValueError("invalid action name")
        if any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_." for c in name):
            raise ValueError("invalid action name")
        registered = RegisteredAction(name, frozenset(roles), parameters, handler)
        self._actions[name] = registered
        return registered

    def names_for_role(self, role: str) -> tuple[str, ...]:
        return tuple(sorted(name for name, entry in self._actions.items() if role in entry.roles))

    def validate(
        self, proposal: ActionProposal, state: Any, now: int
    ) -> tuple[RegisteredAction, BaseModel]:
        """Recheck immutable decision context and present authority at commit.

        Domain handlers subsequently validate their physical/resource rules
        inside the same staged transaction. No handler is invoked here.
        """
        if type(now) is not int or now < 0:
            raise ValueError("validation time must be a nonnegative integer")
        if state.lifecycle == "terminal":
            raise ActionRejected("terminal", "the run is terminal")
        if state.lifecycle != "running":
            raise ActionRejected("not_running", "actor actions require a running simulation")

        # Revalidate even a Python-created object, including nested parameter
        # dictionaries; frozen Pydantic objects do not freeze mutable children.
        try:
            proposal = ActionProposal.model_validate_json(proposal.model_dump_json())
        except (ValueError, TypeError) as exc:
            raise ActionRejected("invalid_envelope", "invalid action envelope") from exc

        if reason := admission_error(proposal, state):
            raise ActionRejected(reason, reason)

        registered = self._actions.get(proposal.action_type)
        if registered is None:
            raise ActionRejected("unknown_action", "action type is not registered")
        actor = state.entities.get(proposal.actor_id)
        if not actor or actor.get("removed") or actor.get("tombstone"):
            raise ActionRejected("actor_unavailable", "actor is unavailable")
        role = actor.get("kind")
        if role not in registered.roles:
            raise ActionRejected("forbidden_action", "actor role cannot perform this action")
        if actor.get("available") is not True:
            raise ActionRejected("actor_unavailable", "actor cannot act in its current state")
        if now < proposal.created_at:
            raise ActionRejected("decision_not_open", "decision window has not opened")
        if now >= proposal.expires_at:
            raise ActionRejected("decision_expired", "decision window has expired")

        snapshot = state.snapshots.get(proposal.snapshot_id)
        if not snapshot:
            raise ActionRejected("unknown_snapshot", "decision snapshot is unavailable")
        if (
            snapshot.get("actor_id") != proposal.actor_id
            or snapshot.get("decision_id") != proposal.decision_id
        ):
            raise ActionRejected("snapshot_mismatch", "snapshot does not belong to this decision")
        if (
            snapshot.get("created_at") != proposal.created_at
            or snapshot.get("expires_at") != proposal.expires_at
        ):
            raise ActionRejected("window_mismatch", "decision window differs from frozen snapshot")
        if proposal.action_type not in snapshot.get("available_actions", ()):
            raise ActionRejected("action_not_visible", "action was not offered in the snapshot")
        known_ids = snapshot.get("known_ids", ())
        if any(target not in known_ids for target in proposal.targets):
            raise ActionRejected("unknown_target", "target was not known in the decision snapshot")
        # An observation may refer to a historical entity. Domain handlers decide
        # whether a tombstoned known target is meaningful for the action; they
        # must never infer extra knowledge from the live world's mere existence.
        if role == "mayor":
            if state.mayor_available is not True:
                raise ActionRejected("mayor_unavailable", "mayor server is unavailable")
            if snapshot.get("server_epoch") != state.server_epoch:
                raise ActionRejected("stale_server_epoch", "server loss invalidated this decision")

        try:
            parameters = registered.parameters.model_validate_json(
                _canonical(proposal.parameters), strict=True
            )
        except (ValidationError, ValueError, TypeError) as exc:
            # Do not echo raw model text or privileged state into actor-facing
            # errors; the engine separately preserves the exact input provenance.
            raise ActionRejected(
                "invalid_parameters", "action parameters failed validation"
            ) from exc
        return registered, parameters
