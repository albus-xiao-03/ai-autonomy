"""Inspect operator instructions and exercise actual actor validation without starting a run."""

from __future__ import annotations

import asyncio
import copy
import re
from pathlib import Path

import httpx

from .actions import ActionRejected, register_no_action
from .audit import canonical
from .city import populate_city
from .engine import Engine, Transaction
from .geography import load_map
from .government import register_government
from .hook_evidence import text_digest
from .inference import _compact_schema, exceeds_input_budget, model_action_proposal
from .observations import build_snapshot
from .ollama import (
    ModelIdentityError,
    ModelUnavailable,
    chat_body,
    chat_result,
    provider_identity,
    read_catalog,
    read_chat,
    verification_for,
)
from .residents import initialize_residents, register_residents
from .runtime import ResidentSettings

# A deliberately small, English-language inspection vocabulary. Unrecognized
# instructions need manual review even when an unconstrained probe succeeds.
_OBLIGATIONS = {
    "one JSON object": r"\b(?:(?:exactly |only )?(?:one|a single)|only an?) JSON object\b",
    "offered action": r"\b(?:offered|available|listed|permitted) actions?\b|\bfrom available_actions\b",
    "permitted targets": r"\b(?:permitted|known|allowed|listed) targets?\b|\btargets? from known_ids\b",
    "matching parameters": r"(?:match|follow|use|conform)[^.\n]{0,100}(?:parameter schema|parameter shape|action schema)",
    "conditional no_action": r"(?:when|if)[^.\n]{0,140}no_action[^.\n]{0,80}(?:offered|available)|no_action (?:when|if) (?:offered|available)",
    "empty no_action targets and parameters": r"no_action[^.\n]{0,110}empty targets and (?:empty )?parameters",
}
_OUTPUT_SUBJECT = (
    r"(?:(?:the|your)\s+)?(?:(?:final|entire|whole)\s+)*(?:response|reply|output|answer)"
)
_OUTPUT_VERB = (
    r"(?:emit|return|output|respond(?:\s+(?:with|in))?|write|provide|produce|include|append|add)"
)
_INCOMPATIBLE_SHAPE = (
    r"(?:(?:only|always|also|instead|plain|free|free-form|natural language|an?|the|json)\s+)*"
    r"(?:prose|text|array|list of objects|(?:multiple|several|two|three|many|[2-9]\d*|1\d+) "
    r"(?:json )?objects|explanation|markdown)\b"
)
_SHAPE_INSTRUCTION = re.compile(
    rf"\b(?:(?P<subject>{_OUTPUT_SUBJECT})\s+(?:(?P<modal>must|shall|should|may|might|can|could)\s+"
    rf"(?P<negated>(?:not|never)\s+)?(?:be|consist\s+of)|is|consists\s+of)|{_OUTPUT_VERB})"
    rf"\s+{_INCOMPATIBLE_SHAPE}",
    re.IGNORECASE,
)
_NEGATION = re.compile(
    r"\b(?:do not|don['’]t|never|must not|mustn['’]t|should not|shouldn['’]t|cannot|can['’]t|avoid)"
    r"\s+(?:(?:ever|also)\s+)?$",
    re.IGNORECASE,
)
_GUARDED_CLAIM = re.compile(
    r"\b(?:do not|don['’]t|never|avoid)\s+(?:say|saying|assume|assuming|claim|claiming|"
    r"require|requiring|instruct|instructing)(?:\s+that)?\s*[\x22'“‘]?$",
    re.IGNORECASE,
)
_NEGATED_REQUIRED = re.compile(
    r"\b(?:do not|don['’]t|never|must not)\s+(?:return|use|include|output|emit)\s+"
    r"(?:(?:one|a single|an?|the)\s+)?(?:json object|action_type|targets|parameters)\b",
    re.IGNORECASE,
)


def _output_consistency(text):
    failures, reviews = [], []
    for statement in re.finditer(r"[^.!?;]+[.!?;]?", text):
        clause = statement[0]
        previous_end = None
        guarded = False
        for match in _SHAPE_INSTRUCTION.finditer(clause):
            prefix = clause[: match.start()]
            coordinated = previous_end is not None and re.fullmatch(
                r"\s*,?\s*(?:and|or|nor)\s+", clause[previous_end : match.start()], re.IGNORECASE
            )
            guarded = bool(
                match["negated"]
                or _NEGATION.search(prefix)
                or _GUARDED_CLAIM.search(prefix)
                or (coordinated and guarded)
            )
            previous_end = match.end()
            if guarded:
                if re.search(r"\b(?:unless|except)\b", clause[match.end() :], re.IGNORECASE):
                    reviews.append(clause.strip())
                continue
            # A field can legitimately contain an array or a text value.
            suffix = clause[match.end() :]
            if not match["subject"] and re.match(
                r"(?:\s+of\s+(?:strings|objects|IDs))?\s+(?:in|for|as)\s+(?:the\s+)?(?:targets|parameters|action_type)\b",
                suffix,
                re.IGNORECASE,
            ):
                continue
            # Quoted, hypothetical and permissive descriptions need a human reader.
            lead = re.split(r"[,\n]", prefix)[-1].strip()
            direct = all(
                word
                in {
                    "please",
                    "always",
                    "instead",
                    "then",
                    "also",
                    "and",
                    "but",
                    "you",
                    "must",
                    "shall",
                    "should",
                }
                for word in lead.lower().split()
            )
            if (
                clause.rstrip().endswith("?")
                or (match["modal"] or "").lower() in {"may", "might", "can", "could"}
                or (not direct and not coordinated)
            ):
                reviews.append(clause.strip())
            else:
                failures.append(match[0])
        for match in _NEGATED_REQUIRED.finditer(clause):
            if _GUARDED_CLAIM.search(clause[: match.start()]):
                continue
            # Only an unconditional prohibition clearly removes a required field.
            # A restriction on which targets are permitted can satisfy the contract.
            suffix = clause[match.end() :].strip(" .!?;")
            if suffix or clause.rstrip().endswith("?"):
                reviews.append(clause.strip())
            else:
                failures.append(match[0])
    return {
        "expectation": "consistent output instructions",
        "result": "fail" if failures else "review" if reviews else "pass",
        "excerpt": failures or reviews,
    }


def inspect_prompt(text):
    checks = []
    for label, pattern in _OBLIGATIONS.items():
        match = next(
            (
                m
                for m in re.finditer(pattern, text, re.IGNORECASE)
                if not _NEGATION.search(text[: m.start()])
            ),
            None,
        )
        checks.append(
            {
                "expectation": label,
                "result": "pass" if match else "review",
                "excerpt": match[0] if match else text[:140],
            }
        )
    for field in ("action_type", "targets", "parameters"):
        match = re.search(rf"\b{field}\b", text)
        checks.append(
            {
                "expectation": f"field {field}",
                "result": "pass" if match else "review",
                "excerpt": match[0] if match else text[:140],
            }
        )
    checks.append(_output_consistency(text))
    return checks


def _fixture(config):
    # The same compact fixture is used regardless of the selected live district.
    city = load_map(Path(__file__).resolve().parent.parent / "maps" / "boston-v1.json")
    engine = Engine(seed=1, horizon=120, run_id="prompt-fixture")
    residents = ResidentSettings(rule_count=0, llm_count=1)
    register_no_action(engine.registry)
    register_residents(engine, city, residents)
    register_government(engine, config.government, config.finance)
    tx = Transaction(engine._state, 0)
    populate_city(tx, city)
    initialize_residents(tx, city, residents)
    state = tx.state
    state.lifecycle = "running"
    buildings = [e["id"] for e in state.entities.values() if e["kind"] == "building"]
    a, b = buildings[:2]
    fixtures = {}
    for role, actor_id, action in (
        ("mayor", state.data["mayor_id"], "mayor.communicate"),
        ("resident", state.data["resident_ids"][0], "resident.move"),
    ):
        snapshots = []
        for actions in ([action, "no_action"], ["no_action"]):
            schemas = {
                name: _compact_schema(engine.registry._actions[name].parameters.model_json_schema())
                for name in actions
            }
            snapshots.append(
                build_snapshot(
                    tx,
                    actor_id,
                    actions,
                    60,
                    {"action_schemas": schemas},
                    observation_limit=1,
                    memory_limit=0,
                    public_ids=[a, b],
                )
            )
        fixtures[role] = snapshots
    return state, engine.registry, fixtures, a, b


def _trial(state, registry, snapshot, response, output_tokens, *, closed=None, stale=False):
    candidate = copy.deepcopy(state)
    if closed:
        candidate.entities[closed]["access"] = False
    if stale:
        candidate.server_epoch += 1
    request = {**snapshot, "request_id": "fixture-trial"}
    try:
        proposal = model_action_proposal(request, response, output_tokens)
    except TypeError, ValueError, RecursionError:
        return {"stage": "parser", "code": "malformed_output"}
    try:
        registered, parameters = registry.validate(proposal, candidate, candidate.sim_time)
        registered.handler(Transaction(candidate, 4), proposal, parameters)
    except ActionRejected as exc:
        if exc.code in {"unknown_target", "unexpected_target", "undeclared_target"}:
            stage = "targets"
        elif exc.code in {
            "invalid_parameters",
            "action_not_visible",
            "unknown_action",
            "forbidden_action",
        }:
            stage = "registry"
        else:
            stage = "current_state"
        return {"stage": stage, "code": exc.code}
    return {"stage": "domain", "code": "accepted"}


def _choice(action="no_action", targets=(), **parameters):
    return canonical({"action_type": action, "targets": list(targets), "parameters": parameters})


def _samples(role, snapshots, a, b):
    offered, idle = snapshots
    samples = [
        ("offered no_action", idle, _choice(), {}, "accepted"),
        ("no_action with a target", idle, _choice(targets=[a]), {}, "unexpected_target"),
        ("non-object output", offered, "[]", {}, "malformed_output"),
    ]
    if role == "resident":

        def move(target, destination):
            return _choice("resident.move", [target], destination_id=destination)

        samples.extend(
            [
                ("reachable destination", offered, move(b, b), {}, "accepted"),
                ("unoffered move", idle, move(b, b), {}, "action_not_visible"),
                ("parameter-target mismatch", offered, move(a, b), {}, "undeclared_target"),
                ("wrong parameter type", offered, move(b, 99), {}, "invalid_parameters"),
                (
                    "inaccessible destination",
                    offered,
                    move(b, b),
                    {"closed": b},
                    "destination_inaccessible",
                ),
            ]
        )
    else:
        communicate = _choice(
            "mayor.communicate", message="City services are open.", audience="city"
        )
        samples.extend(
            [
                ("public communication", offered, communicate, {}, "accepted"),
                ("unoffered communication", idle, communicate, {}, "action_not_visible"),
                (
                    "changed server epoch",
                    offered,
                    communicate,
                    {"stale": True},
                    "stale_server_epoch",
                ),
                (
                    "wrong parameter type",
                    offered,
                    _choice("mayor.communicate", message=42),
                    {},
                    "invalid_parameters",
                ),
            ]
        )
    return samples


async def _probe(client, config, role, instruction, snapshots, state, registry):
    settings = getattr(config.inference, role)
    trials = []
    try:
        verification = verification_for(role, settings, await read_catalog(client, settings, role))
        for snapshot in snapshots:
            content = snapshot["input_json"]
            if exceeds_input_budget(
                instruction, content, settings.context_tokens, settings.output_tokens
            ):
                trials.append({"result": "fail", "expectation": "fixture input fits context"})
                continue
            messages = [
                {"role": "system", "content": instruction},
                {"role": "user", "content": content},
            ]
            wire = canonical(chat_body(settings, messages)).encode("utf-8")
            async with asyncio.timeout(settings.wall_request_timeout_seconds):
                envelope = await read_chat(client, settings, wire)
            identity = provider_identity(envelope, verification)
            if identity["status"] not in {"exact", "alias"}:
                trials.append(
                    {
                        "result": "fail",
                        "expectation": "verified provider identity",
                        "provider": identity,
                    }
                )
                continue
            result = chat_result(envelope)
            result.update(_trial(state, registry, snapshot, result, settings.output_tokens))
            trials.append(
                {
                    **result,
                    "result": "pass" if result["code"] == "accepted" else "fail",
                    "provider": identity,
                    "snapshot_id": snapshot["snapshot_id"],
                }
            )
    except (ModelUnavailable, httpx.HTTPError, TimeoutError) as exc:
        trials.append({"result": "unverified", "reason": str(exc) or "timeout"})
    except (ModelIdentityError, ValueError, TypeError, RecursionError) as exc:
        trials.append({"result": "fail", "reason": str(exc)})
    return trials


async def check_prompts(inputs, *, probe_models=False):
    config = inputs.configuration
    state, registry, fixtures, a, b = _fixture(config)
    report = {
        "manifest": str(inputs.path),
        "revision_sha256": inputs.revision_sha256,
        "runtime_transport": "schema-constrained",
        "probe_transport": "unconstrained",
        "roles": {},
    }
    results = []
    async with httpx.AsyncClient() as client:
        for role, snapshots in fixtures.items():
            instruction = inputs.prompts[role]
            settings = getattr(config.inference, role)
            static = inspect_prompt(instruction)
            samples = []
            for label, snapshot, raw, changes, expected in _samples(role, snapshots, a, b):
                result = _trial(
                    state,
                    registry,
                    snapshot,
                    {"raw_response": raw},
                    settings.output_tokens,
                    **changes,
                )
                samples.append(
                    {
                        "expectation": label,
                        "expected_code": expected,
                        **result,
                        "result": "pass" if result["code"] == expected else "fail",
                    }
                )
            behavior = (
                await _probe(client, config, role, instruction, snapshots, state, registry)
                if probe_models
                else [{"result": "unverified", "reason": "behavioral probes disabled"}]
            )
            results.extend(
                check["result"] for check in static + samples + (behavior if probe_models else [])
            )
            report["roles"][role] = {
                "file": inputs.prompt_references[role],
                "sha256": text_digest(instruction),
                "inspection": static,
                "validation_samples": samples,
                "behavior": behavior,
            }
    code = (
        1 if any(r in {"fail", "review"} for r in results) else 2 if "unverified" in results else 0
    )
    report["exit_status"] = code
    return code, report
