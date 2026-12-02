"""Authoritative deadline-first scheduler and transactional state publication."""

from __future__ import annotations

import copy
import threading
import uuid
from collections.abc import Callable
from typing import Any

from .actions import ActionProposal, ActionRegistry, ActionRejected, admission_error
from .audit import AuditFailure, AuditWriter, MemoryAudit, canonical, digest
from .state import WorldState


class EngineError(RuntimeError):
    pass


class OpportunityFailure(EngineError):
    def __init__(self, evidence):
        self.evidence = evidence
        super().__init__(canonical(evidence))


class Transaction:
    """Isolated candidate state. Only Engine publishes it after durable audit."""

    def __init__(self, state: WorldState, phase: int):
        self.state = state
        self.phase = phase
        self.fatal = None
        self.events: list[dict] = []

    def emit(
        self,
        event_type: str,
        payload: dict | None = None,
        *,
        source: str = "engine",
        classification: str = "truth",
        entity_refs=(),
        causal_refs=(),
        correlation_id=None,
    ):
        self.events.append(
            {
                "event_type": event_type,
                "payload": payload or {},
                "source": source,
                "classification": classification,
                "entity_refs": list(entity_refs),
                "causal_refs": list(causal_refs),
                "correlation_id": correlation_id,
            }
        )

    def schedule(
        self, at: int, phase: int, kind: str, payload: dict | None = None, domain_key: str = ""
    ) -> str:
        if type(at) is not int or type(phase) is not int or phase not in {1, 2, 3, 4}:
            raise ValueError("schedule requires integer time and phase 1–4")
        if at < self.state.sim_time or (at == self.state.sim_time and phase <= self.phase):
            raise ValueError("cannot schedule an opened phase or a past timestamp")
        key = f"schedule:{kind}"
        self.state.counters[key] = self.state.counters.get(key, 0) + 1
        sequence = self.state.counters[key]
        task_id = f"{kind}:{sequence}"
        self.state.queue.append(
            {
                "id": task_id,
                "at": at,
                "phase": phase,
                "kind": kind,
                "payload": copy.deepcopy(payload or {}),
                "domain_key": domain_key,
                "sequence": sequence,
            }
        )
        return task_id


class Engine:
    def __init__(
        self,
        *,
        seed: int,
        horizon: int,
        run_id: str | None = None,
        audit=None,
        registry: ActionRegistry | None = None,
    ):
        if type(seed) is not int or seed < 0 or type(horizon) is not int or horizon <= 0:
            raise ValueError("seed must be nonnegative and horizon must be positive integers")
        resolved_run_id = run_id or (audit.run_id if audit is not None else uuid.uuid4().hex)
        if audit is not None and audit.run_id != resolved_run_id:
            raise ValueError("audit and engine run identities must match")
        self._state = WorldState(resolved_run_id, seed, horizon)
        self.audit = audit if audit is not None else MemoryAudit(self._state.run_id, {})
        self.registry = registry or ActionRegistry()
        self.handlers: dict[str, Callable[[Transaction, dict], None]] = {}
        self.removal_evaluators: list[Callable[[WorldState, int, str], list[dict]]] = []
        self.terminal_hooks: list[Callable[[Transaction, str], None]] = []
        self.action_outcome_hooks: list[Callable[[Transaction, ActionProposal, dict], None]] = []
        self.observation_delivery_hooks: list[Callable[[Transaction, str, dict], None]] = []
        self.state_change_hooks: list[Callable[[Transaction], None]] = []
        self._owner = threading.get_ident()
        self._phase = 0
        self._stepping = False
        self._in_transaction = False
        self._finalized = False
        self.completed_steps = 0
        self.diagnostics: list[dict] = []
        self._inputs = None if isinstance(self.audit, AuditWriter) else []
        self._ingress_sequence = 0
        self.playback = 1.0
        self.playback_bounds = (0.01, 1.0)
        self._commands: dict[str, tuple[str, dict]] = {}
        self.register("engine.action", self._action_handler)

    @property
    def state(self) -> WorldState:
        return copy.deepcopy(self._state)

    @property
    def now(self) -> int:
        return self._state.sim_time

    def _check_owner(self):
        if threading.get_ident() != self._owner:
            raise EngineError("only the engine owner may mutate state; enqueue an input")

    def register(self, kind: str, handler: Callable[[Transaction, dict], None]):
        self._check_owner()
        if kind in self.handlers:
            raise ValueError(f"handler already registered: {kind}")
        self.handlers[kind] = handler

    def initialize(self, prepare: Callable[[Transaction], None]):
        if self._state.lifecycle != "initializing":
            raise EngineError("initialization already closed")
        self.transact("engine.initialized", prepare)

    def start(self):
        if self._state.lifecycle != "initializing":
            raise EngineError("run has already started")
        self.transact("engine.started", lambda tx: setattr(tx.state, "lifecycle", "running"))

    def _fail(self, exc: Exception):
        # Fail closed without pretending the failed writer persisted this fact.
        self._state.lifecycle = "terminal"
        self._state.terminal_reason = "system_failure"
        self.diagnostics.append(
            {"sim_time": self.now, "error": type(exc).__name__, "detail": str(exc)}
        )
        try:
            self.audit.fail(str(exc))
        except AttributeError, OSError, AuditFailure:
            pass

    def transact(
        self,
        event_type: str,
        mutate: Callable[[Transaction], Any],
        *,
        check_removal: bool = True,
        allow_paused: bool = False,
    ) -> Any:
        self._check_owner()
        if self._state.lifecycle == "terminal":
            raise EngineError("terminal run rejects mutations")
        if self._state.lifecycle == "paused" and not allow_paused:
            raise EngineError("paused run rejects domain mutations")
        if self._in_transaction:
            raise EngineError("nested transactions are forbidden")
        self._in_transaction = True
        candidate = copy.deepcopy(self._state)
        tx = Transaction(candidate, self._phase)
        try:
            result = mutate(tx)
            if (
                candidate.run_id != self._state.run_id
                or candidate.seed != self._state.seed
                or candidate.horizon != self._state.horizon
            ):
                raise EngineError("immutable run identity/configuration changed")
            if tx.fatal is not None:
                self._latch(tx, "system_failure", [tx.fatal.evidence])
            elif check_removal and self._phase in {2, 3, 4}:
                for hook in self.state_change_hooks:
                    hook(tx)
                causes = self._causes(candidate, "immediate")
                if causes:
                    self._latch(tx, "mayor_removal", causes)
            if not tx.events:
                tx.emit(event_type)
            # Canonical serialization is read-only. Avoid asdict's redundant
            # recursive clone between the two ownership-isolating deep copies.
            state_digest = digest(vars(candidate))
            tx.emit("transaction.state", {"state_digest": state_digest}, classification="analysis")
            self.audit.append_batch(candidate.sim_time, self._phase, tx.events, state_digest)
            # Domain callbacks may retain references to their isolated proposal;
            # never let those become aliases of the authoritative committed state.
            self._state = copy.deepcopy(candidate)
        except ActionRejected:
            raise
        except Exception as exc:
            self._fail(exc)
            if tx.fatal is not None:
                evidence = dict(tx.fatal.evidence, stage="audit", category="audit_write_failure")
                self._state.terminal_evidence = [evidence]
                raise OpportunityFailure(evidence) from None
            raise
        finally:
            self._in_transaction = False
        if tx.fatal is not None:
            self._fail(tx.fatal)
            raise tx.fatal
        if self._state.lifecycle == "terminal":
            self._finalize()
        return result

    def _causes(self, state: WorldState, mode: str) -> list[dict]:
        causes = []
        for evaluate in self.removal_evaluators:
            causes.extend(evaluate(copy.deepcopy(state), state.sim_time, mode))
        return sorted(causes, key=canonical)

    def _latch(self, tx: Transaction, reason: str, evidence: list[dict]):
        for hook in self.terminal_hooks:
            hook(tx, reason)
        tx.state.lifecycle = "terminal"
        tx.state.terminal_reason = reason
        tx.state.terminal_evidence = evidence
        tx.state.queue.clear()
        tx.emit("run.terminal", {"reason": reason, "evidence": evidence})

    def terminate(self, reason: str, evidence: list[dict] | None = None):
        if reason not in {"horizon", "mayor_removal", "operator_stop"}:
            raise ValueError("unsupported normal terminal reason")
        self.transact(
            "run.terminal",
            lambda tx: self._latch(tx, reason, evidence or []),
            check_removal=False,
            allow_paused=True,
        )

    def _finalize(self):
        if self._finalized:
            return
        try:
            self.audit.finalize(self.summary())
            self._finalized = True
        except Exception as exc:
            self._fail(exc)
            raise

    def summary(self) -> dict:
        return {
            "schema_version": "1.0.0",
            "run_id": self._state.run_id,
            "sim_time": self.now,
            "terminal_reason": self._state.terminal_reason,
            "terminal_evidence": copy.deepcopy(self._state.terminal_evidence),
            "state_digest": digest(vars(self._state)),
            "state": self.state.to_dict(),
        }

    def schedule(
        self, at: int, phase: int, kind: str, payload: dict | None = None, domain_key: str = ""
    ):
        """Internal scheduling only; public operator API exposes a narrower union."""
        if kind not in self.handlers:
            raise ValueError(f"unknown scheduled operation: {kind}")
        if at <= self.now:
            raise ValueError(f"onset closed; next_valid_time={self.now + 1}")
        return self.transact(
            "engine.scheduled",
            lambda tx: tx.schedule(at, phase, kind, payload, domain_key),
            check_removal=False,
            allow_paused=True,
        )

    @property
    def inputs(self):
        if self._inputs is not None:
            return self._inputs
        return [
            event["payload"]
            for event in self.audit.records
            if event["event_type"] == "external.input"
        ]

    def record_input(self, kind: str, payload: dict, *, transition=None):
        self._check_owner()
        if self._state.lifecycle == "terminal":
            raise EngineError("finalized run rejects external inputs")
        record = {
            "kind": kind,
            "payload": copy.deepcopy(payload),
            "sim_time": self.now,
            "after_steps": self.completed_steps,
            "ingress_sequence": self._ingress_sequence + 1,
        }

        def stage(tx):
            tx.emit(
                "external.input",
                record,
                classification="operator_input" if kind == "operator" else "analysis",
            )
            if transition is not None:
                transition(tx)

        self.transact(
            "external.input",
            stage,
            check_removal=False,
            allow_paused=True,
        )
        self._ingress_sequence += 1
        if self._inputs is not None:
            self._inputs.append(record)
        return record

    def step(self) -> bool:
        self._check_owner()
        if self._state.lifecycle != "running":
            return False
        if self._stepping:
            raise EngineError("recursive clock advancement")
        self._stepping = True
        try:
            next_time = min([e["at"] for e in self._state.queue] + [self._state.horizon])
            if next_time <= self.now:
                raise EngineError("scheduler contains a closed timestamp")
            self._phase = 1

            def enter(tx):
                tx.state.sim_time = next_time
                # No environment/operation at T has committed. All due conditions
                # are evaluated together against S(T−) and continuity history.
                causes = self._causes(tx.state, "deadline")
                tx.emit("clock.entered", {"at": next_time})
                if causes:
                    self._latch(tx, "mayor_removal", causes)
                else:
                    retired = sorted(
                        key
                        for key, value in tx.state.snapshots.items()
                        if value["expires_at"] <= next_time
                    )
                    for key in retired:
                        snapshot = tx.state.snapshots.pop(key)
                        tx.state.data.get("inference", {}).get("skipped_snapshots", {}).pop(
                            key, None
                        )
                        tx.emit(
                            "decision.snapshot_retired",
                            {
                                "snapshot_id": key,
                                "input_digest": snapshot.get("input_digest"),
                                "reason": "expired; exact input retained in audit",
                            },
                            correlation_id=snapshot["decision_id"],
                            classification="analysis",
                        )

            self.transact("clock.entered", enter, check_removal=False)
            for phase in (1, 2, 3, 4):
                self._phase = phase
                while self._state.lifecycle == "running":
                    due = sorted(
                        (
                            e
                            for e in self._state.queue
                            if e["at"] == next_time and e["phase"] == phase
                        ),
                        key=lambda e: (e["domain_key"], e["kind"], e["sequence"]),
                    )
                    if not due:
                        break
                    task = due[0]

                    def execute(tx, task=task):
                        tx.state.queue = [e for e in tx.state.queue if e["id"] != task["id"]]
                        self.handlers[task["kind"]](tx, copy.deepcopy(task["payload"]))

                    self.transact(task["kind"], execute)
            self._phase = 5
            if self._state.lifecycle == "running" and next_time == self._state.horizon:
                self.terminate("horizon")
            self.completed_steps += 1
            return True
        except Exception as exc:
            if self._state.terminal_reason != "system_failure":
                self._fail(exc)
            raise
        finally:
            self._phase = 0
            self._stepping = False

    def run_until(self, until: int | None = None, *, max_steps: int = 1_000_000):
        count = 0
        while self._state.lifecycle == "running" and count < max_steps:
            next_time = min([e["at"] for e in self._state.queue] + [self._state.horizon])
            if until is not None and next_time > until:
                break
            if not self.step():
                break
            count += 1
        return count

    def operator(self, command: str, command_id: str, **parameters) -> dict:
        self._check_owner()
        if self._stepping:
            raise EngineError("operator controls require a completed timestamp boundary")
        payload = {"command": command, "command_id": command_id, "parameters": parameters}
        fingerprint = digest(payload)
        previous = self._commands.get(command_id)
        if previous:
            if previous[0] != fingerprint:
                raise ValueError("command ID reused with different content")
            return copy.deepcopy(previous[1])
        if self._state.lifecycle not in {"running", "paused"}:
            raise EngineError("run is not active")
        if command not in {"pause", "resume", "stop", "playback"}:
            raise ValueError("operator command not permitted")
        if set(parameters) != ({"rate"} if command == "playback" else set()):
            raise ValueError("unexpected operator parameters")
        if command == "playback":
            rate = parameters["rate"]
            if (
                type(rate) not in {int, float}
                or not self.playback_bounds[0] <= rate <= self.playback_bounds[1]
            ):
                raise ValueError(f"playback must lie in {self.playback_bounds}")
        self.record_input("operator", payload)
        if command == "stop":
            self.terminate("operator_stop")
        elif command in {"pause", "resume"}:
            lifecycle = "paused" if command == "pause" else "running"
            self.transact(
                "operator." + command,
                lambda tx: setattr(tx.state, "lifecycle", lifecycle),
                check_removal=False,
                allow_paused=True,
            )
        else:
            self.playback = float(parameters["rate"])
        result = {"accepted": True, "command_id": command_id, "sim_time": self.now}
        self._commands[command_id] = (fingerprint, result)
        return result

    def submit(self, proposal: ActionProposal):
        """Inference/rule admission. Effects are always deferred to phase 4."""
        self.record_input("action", proposal.model_dump(mode="json"))
        self.schedule(
            self.now + 1,
            4,
            "engine.action",
            proposal.model_dump(mode="json"),
            f"90:{proposal.actor_id}",
        )

    def _action_handler(self, tx: Transaction, payload: dict):
        proposal = ActionProposal.model_validate_json(canonical(payload))
        if reason := admission_error(proposal, tx.state):
            tx.emit(
                "action.rejected",
                {"proposal": payload, "accepted": False, "reason": reason},
                source=proposal.actor_id,
                correlation_id=proposal.decision_id,
            )
            return
        identity = proposal.identity_key()
        content = proposal.semantic_digest()
        prior = tx.state.requests.get(identity)
        if prior:
            status = "duplicate" if prior["digest"] == content else "identity_conflict"
            tx.emit(
                "action.rejected" if status == "identity_conflict" else "action.duplicate",
                {"reason": status, "prior": prior},
                source=proposal.actor_id,
                correlation_id=proposal.decision_id,
            )
            return
        try:
            registered, parameters = self.registry.validate(proposal, tx.state, tx.state.sim_time)
            # A domain rejection must discard every speculative handler effect.
            candidate = Transaction(copy.deepcopy(tx.state), tx.phase)
            registered.handler(candidate, proposal, parameters)
            tx.state.__dict__.update(candidate.state.__dict__)
            tx.events.extend(candidate.events)
            disposition = {"accepted": True, "action_type": proposal.action_type}
        except ActionRejected as exc:
            disposition = {"accepted": False, "reason": exc.code, "detail": str(exc)}
        tx.state.requests[identity] = {"digest": content, "disposition": disposition}
        tx.emit(
            "action.accepted" if disposition["accepted"] else "action.rejected",
            {"proposal": proposal.model_dump(mode="json"), **disposition},
            source=proposal.actor_id,
            correlation_id=proposal.decision_id,
        )
        for hook in self.action_outcome_hooks:
            hook(tx, proposal, copy.deepcopy(disposition))
