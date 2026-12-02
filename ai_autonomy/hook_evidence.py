"""Frozen input-selection evidence shared by admission, replay and analysis."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict, deque
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .audit import canonical, digest

Digest = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]
CONTRACT = "1.0.0"
INFER = {"unbound_raw", "bound_raw", "transformed"}


def text_digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)


class BindingIdentity(Evidence):
    kind: Literal["function", "class"]
    entry: str
    qualname: str
    sha256: Digest | None
    provenance: Literal["entry_bytes", "source_file", "unavailable"]

    @model_validator(mode="after")
    def validate_fingerprint(self):
        if (self.sha256 is None) != (self.provenance == "unavailable"):
            raise ValueError("fingerprint differs from source provenance")
        return self


class HookOutcome(Evidence):
    schema_version: Literal["1.0.0"]
    run_id: str
    opportunity_id: str
    decision_id: str
    snapshot_id: str
    actor_id: str
    role: Literal["mayor", "resident"]
    at: Annotated[int, Field(ge=0)]
    raw_digest: Digest
    binding: BindingIdentity | None
    disposition: Literal["unbound_raw", "bound_raw", "transformed", "skipped", "failed"]
    effective_digest: Digest | None
    effective_json: str | None
    failure: str | None

    @model_validator(mode="after")
    def consistent(self):
        if (self.binding is None) != (self.disposition == "unbound_raw"):
            raise ValueError("binding differs from hook disposition")
        if (self.disposition == "failed") != (self.failure is not None):
            raise ValueError("hook failure category differs from disposition")
        if (self.disposition in INFER) != (self.effective_digest is not None):
            raise ValueError("effective identity differs from disposition")
        if (self.disposition == "transformed") != (self.effective_json is not None):
            raise ValueError("transformed input missing or unexpected")
        if self.effective_json is not None:
            if (
                canonical(json.loads(self.effective_json)) != self.effective_json
                or text_digest(self.effective_json) != self.effective_digest
            ):
                raise ValueError("transformed input is noncanonical or digest differs")
        elif self.disposition in INFER and self.effective_digest != self.raw_digest:
            raise ValueError("pass-through digest differs from snapshot")
        return self


class OutcomeCursor:
    def __init__(self, binding, events):
        self.binding = binding
        self.remaining = deque(
            event["payload"] for event in events if event["event_type"] == "inference.hook_outcome"
        )

    def consume(self, expected):
        if not self.remaining:
            raise ValueError(f"missing hook outcome for {expected['opportunity_id']}")
        outcome = HookOutcome.model_validate(self.remaining.popleft()).model_dump()
        if any(outcome[key] != value for key, value in expected.items()):
            raise ValueError(f"hook outcome mismatch for {expected['opportunity_id']}")
        return outcome


def verify_hook_evidence(events, metadata, state):
    """Join committed evidence by identity and transaction, including retired decisions."""
    by_kind = defaultdict(list)
    for event in events:
        by_kind[event["event_type"]].append(event)
    configs = [e["payload"] for e in by_kind["inference.configured"]]
    data = state["data"].get("inference", {})
    if not any("hook_contract" in item for item in (metadata, data, *configs)):
        if by_kind["inference.hook_outcome"] or any(
            "hook_disposition" in e["payload"] for e in by_kind["inference.opportunity"]
        ):
            raise ValueError("hook outcome without declared contract")
        return {}
    if len(configs) != 1:
        raise ValueError("missing or duplicate inference configuration")
    config = configs[0]
    for item in (metadata, config, data):
        if (
            item.get("hook_contract") != CONTRACT
            or "observation_filter" not in item
            or item["observation_filter"] != metadata.get("observation_filter")
        ):
            raise ValueError("inconsistent hook contract or binding")
    run_config = metadata.get("configuration", {})
    if "inference" in run_config and run_config["inference"] != config["settings"]:
        raise ValueError("manifest inference settings differ from committed configuration")
    if metadata["observation_filter"] is not None:
        BindingIdentity.model_validate(metadata["observation_filter"])
    roles = {
        role: sorted(
            actor_id
            for actor_id, actor in state["entities"].items()
            if actor.get("driver") == "llm" and actor["kind"] == role
        )
        for role in ("mayor", "resident")
    }
    if (
        roles != config["actors"]
        or roles != data["actors"]
        or data["settings"] != config["settings"]
    ):
        raise ValueError("inference configuration differs from actor set or settings")

    snapshots, outcomes, admitted = _verify_selections(by_kind, events, metadata, state, roles)
    _verify_attempts(
        by_kind, data["requests"], admitted, outcomes, snapshots, config, state["seed"]
    )
    return outcomes


def _insert_unique(index, key, value, label):
    if key in index:
        raise ValueError(f"duplicate {label}: {key}")
    index[key] = value


def verify_skipped_action_events(events):
    """A duplicate on a skipped decision must cite an earlier ledger rejection."""
    rejections = {}
    for event in events:
        payload = event["payload"]
        decision = event["correlation_id"]
        source = event.get("source")  # Derived event labels omit the source.
        if event["event_type"] == "action.rejected":
            if payload.get("reason") == "identity_conflict" and set(payload) == {"reason", "prior"}:
                continue
            proposal = payload.get("proposal")
            if (
                payload.get("accepted") is False
                and proposal
                and proposal["decision_id"] == decision
                and ("source" not in event or source == proposal["actor_id"])
            ):
                # Admission rejections have no ledger entry or detail. Only the
                # registry/domain rejection can be repeated through deduplication.
                if "detail" in payload:
                    key = (decision, source, digest(proposal))
                    rejections[key] = {k: v for k, v in payload.items() if k != "proposal"}
                continue
        elif (
            event["event_type"] == "action.duplicate"
            and set(payload) == {"reason", "prior"}
            and payload["reason"] == "duplicate"
        ):
            prior = payload["prior"]
            disposition = prior["disposition"]
            if (
                set(prior) == {"disposition", "digest"}
                and disposition.get("accepted") is False
                and rejections.get((decision, source, prior["digest"])) == disposition
            ):
                continue
        raise ValueError(f"effect or unmatched action on skipped decision: {event['event_id']}")


def verify_rule_selection(selection, snapshot):
    proposal = selection["proposal"]
    if (
        selection["input_digest"] != snapshot["input_digest"]
        or selection["snapshot_id"] != snapshot["snapshot_id"]
        or proposal["request_id"] != snapshot["decision_id"]
        or any(
            proposal[key] != snapshot[key]
            for key in ("actor_id", "decision_id", "snapshot_id", "created_at", "expires_at")
        )
    ):
        raise ValueError(f"rule selection differs from snapshot: {snapshot['snapshot_id']}")


def _verify_selections(by_kind, events, metadata, state, roles):
    from .observations import DecisionSnapshot

    data = state["data"]["inference"]
    snapshots, outcomes, opportunities, rules = {}, {}, {}, {}
    for event in by_kind["decision.snapshot"]:
        snapshot = DecisionSnapshot.model_validate(event["payload"])
        _insert_unique(snapshots, snapshot.snapshot_id, event, "snapshot")
    for event in by_kind["resident.rule_selected"]:
        _insert_unique(rules, event["payload"]["snapshot_id"], event, "rule selection")
    for event in by_kind["inference.hook_outcome"]:
        outcome = HookOutcome.model_validate(event["payload"]).model_dump()
        _insert_unique(outcomes, outcome["snapshot_id"], outcome, "hook outcome")
    for event in by_kind["inference.opportunity"]:
        op = event["payload"]
        _insert_unique(opportunities, op["opportunity_id"], event, "opportunity")
    if [e["payload"] for e in opportunities.values()] != data["opportunities"]:
        raise ValueError("committed opportunity order differs from inference state")

    requests = data["requests"]
    admitted = set()
    skipped_decisions = set()
    bound = {e["payload"]["snapshot_id"]: e for e in by_kind["inference.hook_outcome"]}
    for sid, event in snapshots.items():
        snap = event["payload"]
        actor = state["entities"][snap["actor_id"]]
        if (
            json.loads(snap["input_json"])["role"] != actor["kind"]
            or event["source"] != actor["id"]
            or event["entity_refs"] != [actor["id"]]
            or event["correlation_id"] != snap["decision_id"]
            or event["sim_time"] != snap["created_at"]
        ):
            raise ValueError(f"snapshot role, time or ownership differs from actor: {sid}")
        if actor["id"] not in roles.get(actor["kind"], ()):
            if sid in outcomes or sid not in rules or actor.get("driver") != "rule":
                raise ValueError(f"invalid rule snapshot classification: {sid}")
            selection = rules[sid]
            if (
                selection["source"] != actor["id"]
                or selection["entity_refs"] != [actor["id"]]
                or selection["correlation_id"] != snap["decision_id"]
                or selection["batch_id"] != event["batch_id"]
                or selection["sequence"] != event["sequence"] + 1
            ):
                raise ValueError(f"rule selection event differs from snapshot: {sid}")
            verify_rule_selection(selection["payload"], snap)
            continue
        if sid in rules or sid not in outcomes:
            raise ValueError(f"missing hook outcome or unexpected rule selection: {sid}")
        outcome = outcomes[sid]
        oid = outcome["opportunity_id"]
        op_event = opportunities.get(oid)
        if not op_event:
            raise ValueError(f"missing hook opportunity: {oid}")
        op = op_event["payload"]
        if outcome["disposition"] == "failed":
            raise ValueError(f"finalized audit contains a failed hook opportunity: {oid}")
        if (
            bound[sid]["correlation_id"] != oid
            or bound[sid]["source"] != actor["id"]
            or outcome["run_id"] != state["run_id"]
            or outcome["binding"] != metadata["observation_filter"]
            or any(outcome[k] != snap[k] for k in ("actor_id", "decision_id"))
            or outcome["at"] != snap["created_at"]
            or outcome["raw_digest"] != snap["input_digest"]
            or outcome["role"] != actor["kind"]
            or op.get("snapshot_id") != sid
            or any(op[k] != outcome[k] for k in ("role", "at", "actor_id"))
            or op.get("hook_disposition") != outcome["disposition"]
            or not op["eligible"]
            or not event["batch_id"] == bound[sid]["batch_id"] == op_event["batch_id"]
            or not event["sequence"] < bound[sid]["sequence"] < op_event["sequence"]
        ):
            raise ValueError(f"hook outcome differs from snapshot/opportunity: {oid}")
        rid = op["request_id"]
        if outcome["disposition"] in INFER:
            req = requests.get(rid)
            if (
                not req
                or rid in admitted
                or op["disposition"] != "admitted"
                or req["request_id"] != rid
                or req["effective_digest"] != outcome["effective_digest"]
                or req["hook_disposition"] != outcome["disposition"]
                or any(
                    req[k] != outcome[k]
                    for k in ("actor_id", "role", "snapshot_id", "opportunity_id", "decision_id")
                )
                or any(req[k] != snap[k] for k in ("created_at", "expires_at", "server_epoch"))
            ):
                raise ValueError(f"request admission differs from hook outcome: {oid}")
            admitted.add(rid)
        elif rid is not None or op["disposition"] != "hook_" + outcome["disposition"]:
            raise ValueError(f"unexpected admission for hook disposition: {oid}")
        else:
            skipped_decisions.add(snap["decision_id"])
    if (
        set(outcomes) - snapshots.keys()
        or set(rules) - snapshots.keys()
        or admitted != set(requests)
    ):
        raise ValueError("orphan hook outcome, rule selection or admission")
    for event in opportunities.values():
        op = event["payload"]
        if (
            op["actor_id"] not in roles.get(op["role"], ())
            or op["at"] != event["sim_time"]
            or event["source"] != op["actor_id"]
            or op["cadence_seconds"] != data["settings"][op["role"]]["cadence_seconds"]
            or op["disposition"]
            not in {"admitted", "hook_skipped", "busy", "overload_rejected", "world_unavailable"}
            or op["eligible"] is not (op["disposition"] != "world_unavailable")
        ):
            raise ValueError(
                f"inconsistent opportunity eligibility/identity: {op['opportunity_id']}"
            )
        if op["disposition"] in {"admitted", "hook_skipped"}:
            if (
                outcomes.get(op.get("snapshot_id"), {}).get("opportunity_id")
                != op["opportunity_id"]
            ):
                raise ValueError(f"missing outcome for opportunity: {op['opportunity_id']}")
        elif op["request_id"] is not None or "snapshot_id" in op or "hook_disposition" in op:
            raise ValueError(f"ineligible hook selection: {op['opportunity_id']}")
    for entity in state["entities"].values():
        if entity.get("decision_id") in skipped_decisions:
            raise ValueError(f"decision-owned effect on skipped decision: {entity['decision_id']}")
    verify_skipped_action_events(
        event
        for event in events
        if event["correlation_id"] in skipped_decisions
        and event["event_type"] not in {"decision.snapshot", "decision.snapshot_retired"}
    )
    for event in by_kind["action.accepted"]:
        if (
            event["payload"]["proposal"]["decision_id"] in skipped_decisions
            or outcomes.get(event["payload"]["proposal"]["snapshot_id"], {}).get("disposition")
            == "skipped"
        ):
            raise ValueError(f"accepted skipped decision: {event['event_id']}")

    return snapshots, outcomes, admitted


def _verify_attempts(by_kind, requests, admitted, outcomes, snapshots, config, seed):
    from .inference import SYSTEM

    inputs, dispositions, starts, replies = {}, {}, {}, {}
    prompts, ordinals = defaultdict(list), defaultdict(int)
    admissions = {
        event["payload"]["request_id"]: event["sequence"]
        for event in by_kind["inference.opportunity"]
        if event["payload"]["request_id"] is not None
    }
    for i, event in enumerate(by_kind["external.input"], 1):
        if event["payload"]["ingress_sequence"] != i:
            raise ValueError(f"invalid ingress sequence: {event['event_id']}")
        if event["payload"]["kind"] == "inference_lifecycle":
            _insert_unique(inputs, event["batch_id"], event, "inference ingress in batch")
    for event in by_kind["inference.disposition"]:
        rid = event["payload"]["request_id"]
        _insert_unique(dispositions, rid, event, "final inference disposition")
        if (
            event["payload"] != requests.get(rid)
            or event["correlation_id"] != rid
            or event["source"] != requests[rid]["actor_id"]
        ):
            raise ValueError(f"request differs from its committed disposition: {rid}")
    if dispositions.keys() != requests.keys():
        raise ValueError("missing request disposition in finalized audit")
    for event in by_kind["inference.lifecycle"]:
        payload = event["payload"]
        rid = payload["request_id"]
        ingress = inputs.pop(event["batch_id"], None)
        if (
            rid not in admitted
            or not ingress
            or ingress["payload"]["payload"] != payload
            or not admissions[rid] < ingress["sequence"] < event["sequence"]
            or event["source"] != requests[rid]["actor_id"]
            or event["correlation_id"] != rid
            or payload["kind"]
            not in {
                "queued",
                "started",
                "response",
                "transport_error",
                "queue_timeout",
                "context_budget",
                "world_cancelled",
            }
        ):
            raise ValueError(f"unmatched lifecycle admission or input: {rid}")
        if payload["kind"] == "started":
            _insert_unique(starts, event["batch_id"], event, "start in batch")
            ordinals[rid] += 1
        if payload["kind"] in {"started", "response", "transport_error"}:
            if (
                type(payload.get("attempt")) is not int
                or not 0 < payload["attempt"] == ordinals[rid]
            ):
                raise ValueError(f"invalid committed attempt ordinal: {rid}")
            if payload["kind"] != "started":
                _insert_unique(replies, (rid, payload["attempt"]), payload, "attempt reply")
        if payload["kind"] in {"started", "response", "transport_error"} and any(
            payload.get(key) != requests[rid][key]
            for key in (
                "actor_id",
                "decision_id",
                "snapshot_id",
                "opportunity_id",
                "effective_digest",
            )
        ):
            raise ValueError(f"lifecycle identity differs from request: {rid}")
    if inputs:
        raise ValueError("unmatched inference ingress")
    required_prompt_fields = {
        "actor_id",
        "attempt",
        "decision_id",
        "effective_digest",
        "messages",
        "model",
        "model_digest",
        "opportunity_id",
        "options",
        "prompt_digest",
        "request_id",
        "snapshot_id",
    }
    for event in by_kind["inference.prompt"]:
        p = event["payload"]
        rid = p["request_id"]
        lifecycle = starts.pop(event["batch_id"], None)
        if (
            p.keys() != required_prompt_fields
            or rid not in admitted
            or lifecycle is None
            or lifecycle["sequence"] >= event["sequence"]
            or event["source"] != requests[rid]["actor_id"]
        ):
            raise ValueError(f"missing or inconsistent prompt identity: {rid}")
        start = lifecycle["payload"]
        if any(start.get(k) != v for k, v in p.items()):
            raise ValueError(f"prompt differs from committed start: {rid}")
        req = requests[rid]
        outcome = outcomes[req["snapshot_id"]]
        content = (
            outcome["effective_json"]
            if outcome["disposition"] == "transformed"
            else snapshots[req["snapshot_id"]]["payload"]["input_json"]
        )
        expected = [
            {"role": "system", "content": SYSTEM.format(role=req["role"])},
            {"role": "user", "content": content},
        ]
        if (
            p["attempt"] != len(prompts[rid]) + 1
            or p["opportunity_id"] != outcome["opportunity_id"]
            or p["effective_digest"] != outcome["effective_digest"]
            or p["prompt_digest"] != digest(expected)
            or p["messages"] != expected
        ):
            raise ValueError(f"attempt differs from selected input: {rid}")
        if len(req["attempts"]) < p["attempt"]:
            raise ValueError(f"start without request attempt: {rid}")
        attempt = req["attempts"][p["attempt"] - 1]
        if (
            attempt["attempt"] != p["attempt"]
            or attempt["wall_started"] != start["wall_elapsed"]
            or attempt["wall_queue_wait"] != start["queue_wait"]
        ):
            raise ValueError(f"request attempt differs from committed start: {rid}")
        if attempt["outcome"] is not None:
            reply = replies.get((rid, p["attempt"]))
            if (
                not reply
                or reply["kind"] != attempt["outcome"]
                or reply["wall_inference"] != attempt["wall_inference"]
            ):
                raise ValueError(f"request attempt differs from committed response: {rid}")
        prompts[rid].append(p)
    for rid, req in requests.items():
        entries = prompts[rid]
        if req.get("prompt_digest") != (entries[-1]["prompt_digest"] if entries else None):
            raise ValueError(f"request prompt digest differs from committed sends: {rid}")
        if req["completed_responses"] != sum(a["outcome"] == "response" for a in req["attempts"]):
            raise ValueError(f"request response count differs from its attempts: {rid}")
        settings = config["settings"][req["role"]]
        options = {
            "num_ctx": settings["context_tokens"],
            "num_predict": settings["output_tokens"],
            "temperature": settings["temperature"],
            "seed": seed,
        }
        if settings.get("threads") is not None:
            options["num_thread"] = settings["threads"]
        if any(
            p["options"] != options
            or p["model"] != settings["model"]
            or p["model_digest"] != settings["model_digest"]
            for p in entries
        ):
            raise ValueError(f"attempt model or options differ from admission: {rid}")
    if starts or any(len(prompts[rid]) != len(req["attempts"]) for rid, req in requests.items()):
        raise ValueError("request attempt count differs from committed sends")
