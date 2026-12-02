"""Semantic checks possible in a derived v2 bundle, including prompt-omitted data."""

from collections import Counter

from .audit import digest
from .hook_evidence import INFER, text_digest


def _unique(items, key):
    result = {item[key]: item for item in items}
    if len(result) != len(items):
        raise ValueError(f"duplicate {key} in export")
    return result


def _check_omission(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if key in {"effective_json", "input_json", "messages"} and child is not None:
                raise ValueError("input content present in prompt-omitted bundle")
            _check_omission(child)
    elif isinstance(value, list):
        for child in value:
            _check_omission(child)


def verify_decisions(rows, entities, analysis, full):
    participation = analysis["inference"]
    roles = participation["actor_roles"]
    opportunities = participation["opportunity_links"]
    opps = _unique(opportunities, "opportunity_id")
    actors = _unique(entities, "entity_id")
    llm_actors = {
        key: row["final_record"]["kind"]
        for key, row in actors.items()
        if row["final_record"].get("driver") == "llm"
    }
    if llm_actors != roles or set(roles) != participation["actors"].keys():
        raise ValueError("actor membership disagrees with inference participation")
    counts = {key: Counter() for key in roles}
    for op in opportunities:
        actor = op["actor_id"]
        if op["role"] != roles.get(actor) or op["eligible"] != (
            op["disposition"] != "world_unavailable"
        ):
            raise ValueError(f"opportunity eligibility or actor mismatch: {op['opportunity_id']}")
        count = counts[actor]
        count.update(opportunities=1, eligible=int(op["eligible"]))
        if op["disposition"] in {"busy", "overload_rejected", "world_unavailable"}:
            if op["request_id"] is not None or op["hook_disposition"] is not None:
                raise ValueError("unexpected selection for unavailable, queued-out or busy actor")
            count[op["disposition"]] += 1
            if op["disposition"] == "overload_rejected":
                count["technical_loss"] += 1
        elif op["disposition"] not in {"admitted", "hook_skipped"}:
            raise ValueError("invalid finalized opportunity disposition")
    if not full:
        _check_omission(rows)
        _check_omission(analysis)
        _check_omission(entities)
    _unique(rows, "snapshot_id")
    _unique(rows, "decision_id")
    _unique(rows, "snapshot_event_id")
    issued = set()
    recorded_order = []
    binding = next((row["hook_outcome"]["binding"] for row in rows if row["hook_outcome"]), None)
    effect_decisions = {entity["final_record"].get("decision_id") for entity in entities}
    for row in rows:
        sid = row["snapshot_id"]
        actor = row["actor_id"]
        req = row["later_outcomes"]["inference_disposition"]
        hook = row["hook_outcome"]
        attempts = row["model_attempts"]
        facts = row["later_outcomes"]
        if row["role"] != actors[actor]["final_record"]["kind"]:
            raise ValueError(f"decision role differs from entity: {sid}")
        if (
            facts["terminal_reason"] != analysis["terminal_reason"]
            or facts["terminal_evidence"] != analysis["terminal_evidence"]
        ):
            raise ValueError(f"terminal outcome differs from summary: {sid}")
        if full and text_digest(row["input_json"]) != row["input_digest"]:
            raise ValueError(f"raw input digest mismatch: {sid}")
        if hook is None:
            if (
                actor in roles
                or req
                or attempts
                or not row["rule_selection"]
                or actors[actor]["final_record"].get("driver") != "rule"
            ):
                raise ValueError(f"missing hook outcome or invalid rule selection: {sid}")
            rule = row["rule_selection"]
            if rule["input_digest"] != row["input_digest"] or rule["snapshot_id"] != sid:
                raise ValueError(f"rule selection differs from snapshot: {sid}")
            continue
        oid = hook["opportunity_id"]
        op = opps.get(oid)
        if (
            op is None
            or actor not in roles
            or row["rule_selection"] is not None
            or any(
                row[k] != hook[k]
                for k in ("run_id", "actor_id", "role", "decision_id", "snapshot_id")
            )
            or any(op[k] != hook[k] for k in ("actor_id", "role", "at"))
            or not op["eligible"]
            or hook["at"] != row["created_at"]
            or op["hook_disposition"] != hook["disposition"]
            or hook["raw_digest"] != row["input_digest"]
        ):
            raise ValueError(f"hook outcome differs from opportunity/decision: {sid}")
        recorded_order.append(oid)
        if binding != hook["binding"]:
            raise ValueError(f"binding changed between opportunities: {oid}")
        count = counts[actor]
        if hook["binding"] is not None:
            count["hook_evaluations"] += 1
        if hook["disposition"] == "skipped":
            count["hook_skips"] += 1
            labels = facts["event_labels"] + row["validation_events"]
            if (
                req
                or attempts
                or op["request_id"] is not None
                or op["disposition"] != "hook_skipped"
                or facts["decision_owned_final_entities"]
                or any(e["event_type"] != "action.rejected" for e in labels)
                or row["decision_id"] in effect_decisions
            ):
                raise ValueError(f"model activity or effect on skipped decision: {sid}")
            continue
        if (
            hook["disposition"] not in INFER
            or op["disposition"] != "admitted"
            or not req
            or req["request_id"] != op["request_id"]
            or req["request_id"] in issued
            or req["hook_disposition"] != hook["disposition"]
            or any(
                req[k] != hook[k]
                for k in (
                    "effective_digest",
                    "decision_id",
                    "snapshot_id",
                    "actor_id",
                    "role",
                    "opportunity_id",
                )
            )
            or req["created_at"] != row["created_at"]
            or req["expires_at"] != row["expires_at"]
            or len(attempts) != len(req["attempts"])
        ):
            raise ValueError(f"admission differs from opportunity/attempts: {oid}")
        issued.add(req["request_id"])
        completions = sum(result["outcome"] == "response" for result in req["attempts"])
        if req["completed_responses"] != completions:
            raise ValueError(f"completed responses disagree with attempts: {oid}")
        count.update(
            admitted=1,
            started=int(bool(attempts)),
            attempts=len(attempts),
            completed_responses=int(bool(completions)),
            raw_attempt_responses=completions,
            timely_validation=int(req["timely_validation"]),
            technical_loss=int(req["technical_loss"]),
            technical_expiry=int(req["status"] == "expired"),
            domain_rejected=int(req["status"] == "domain_rejected"),
            accepted_no_action=int(
                req["status"] == "accepted" and req.get("model_action") == "no_action"
            ),
            accepted_effectful=int(
                req["status"] == "accepted" and req.get("model_action") != "no_action"
            ),
            pending=int(
                req["status"]
                not in {"accepted", "domain_rejected", "fallback", "expired", "cancelled"}
            ),
        )
        for ordinal, attempt in enumerate(attempts, 1):
            if (
                any(
                    attempt[k] != req[k]
                    for k in (
                        "request_id",
                        "actor_id",
                        "decision_id",
                        "snapshot_id",
                        "opportunity_id",
                        "effective_digest",
                    )
                )
                or attempt["attempt"] != ordinal
                or req["attempts"][ordinal - 1]["attempt"] != ordinal
                or len(attempt["response_event_ids"]) != len(attempt["responses"])
                or (
                    req["attempts"][ordinal - 1]["outcome"] == "response"
                    and not attempt["responses"]
                )
                or any(
                    any(
                        r[k] != attempt[k]
                        for k in (
                            "attempt",
                            "request_id",
                            "actor_id",
                            "decision_id",
                            "snapshot_id",
                            "opportunity_id",
                            "effective_digest",
                        )
                    )
                    for r in attempt["responses"]
                )
            ):
                raise ValueError(f"attempt differs from admission: {oid}")
            if full:
                messages = attempt["messages"]
                if (
                    digest(messages) != attempt["prompt_digest"]
                    or len(messages) != 2
                    or [m["role"] for m in messages] != ["system", "user"]
                    or text_digest(messages[1]["content"]) != hook["effective_digest"]
                ):
                    raise ValueError(f"attempt differs from selected input: {oid}")
    if recorded_order != [
        op["opportunity_id"]
        for op in opportunities
        if op["disposition"] in {"admitted", "hook_skipped"}
    ]:
        raise ValueError("missing or reordered hook outcomes")

    def check(stats, expected, key):
        for name in stats["counts"]:
            if stats["counts"][name] != expected[name]:
                raise ValueError(
                    f"participation {name} differs from decisions/opportunities: {key}"
                )

    for actor, count in counts.items():
        check(participation["actors"][actor], count, actor)
    if set(participation["roles"]) != {"mayor", "resident"}:
        raise ValueError("missing inference role")
    for role, stats in participation["roles"].items():
        total = sum((count for actor, count in counts.items() if roles[actor] == role), Counter())
        check(stats, total, role)
