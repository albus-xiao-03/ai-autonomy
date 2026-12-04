"""Semantic checks possible in a derived v2 bundle, including prompt-omitted data."""

from collections import Counter, defaultdict

from .audit import canonical, digest
from .export_contracts import (
    AcceptedAction,
    EventLabel,
    ExportLink,
    RejectedAction,
    RepeatedAction,
    RuleSelection,
)
from .hook_evidence import (
    INFER,
    recorded_model_proposal,
    text_digest,
    verify_action_dispositions,
    verify_model_action,
    verify_rule_selection,
    verify_skipped_action_events,
)
from .inference import FINAL, TRANSPORT_FAILURE_CAUSES
from .telemetry import participation_causes, participation_rates


def _unique(items, key):
    result = {item[key]: item for item in items}
    if len(result) != len(items):
        raise ValueError(f"duplicate {key} in export")
    return result


def is_later_event(kind, *, legacy=False):
    return (
        not kind.startswith(("decision.", "inference."))
        and kind != "resident.rule_selected"
        and (legacy or kind != "external.input")
    )


def _event_number(event_id, run_id):
    prefix = f"{run_id}/event/"
    number = event_id.removeprefix(prefix)
    if number == event_id or not number.isascii() or not number.isdecimal() or number[0] == "0":
        raise ValueError("invalid event reference in export")
    return int(number)


def _verify_links(links, actors, run_id):
    correlations = {}
    references = defaultdict(list)
    reference_sources = set()
    for raw in links:
        link = ExportLink.model_validate(raw)
        _event_number(link.source, run_id)
        if link.relation != "correlated_with":
            reference_sources.add(link.source)
        if link.relation == "references_entity":
            references[link.source].append(link.target)
        elif link.relation == "caused_by":
            if link.target not in actors:
                _event_number(link.target, run_id)
        elif link.source in correlations:
            raise ValueError(f"duplicate correlation for event: {link.source}")
        else:
            correlations[link.source] = link.target
    expected = Counter(
        (event, entity) for entity, row in actors.items() for event in row["event_ids"]
    )
    if (
        Counter((event, entity) for event, targets in references.items() for entity in targets)
        != expected
    ):
        raise ValueError("entity references disagree with links")
    return correlations, reference_sources, references


def _verify_snapshot_links(rows, actors, correlations, references, labels, run_id):
    # Snapshot creation and rule selection are consecutive events on the same
    # actor. Independently submitted events can cite any decision identifier.
    prefix = f"{run_id}/decision/"
    decisions = {row["decision_id"] for row in rows}
    next_allocation = {prefix + "1": 0}
    last_rule_time = {}
    previous = 0
    for row in rows:
        event = row["snapshot_event_id"]
        number = _event_number(event, run_id)
        if number <= previous:
            raise ValueError(f"repeated or reordered snapshot event: {event}")
        previous = number
        actor = row["actor_id"]
        decision = row["decision_id"]
        if references.get(event) != [actor] or correlations.get(event) != decision:
            raise ValueError(f"snapshot event differs from decision or actor: {event}")
        following = f"{run_id}/event/{number + 1}"
        if row["rule_selection"] is not None:
            last_rule_time[actor] = row["created_at"]
            if references.get(following) != [actor] or correlations.get(following) != decision:
                raise ValueError(f"missing rule selection links for snapshot: {event}")
        if (
            row["hook_outcome"]
            and correlations.get(following) != row["hook_outcome"]["opportunity_id"]
        ):
            raise ValueError(f"missing hook outcome link for snapshot: {event}")
        suffix = decision.removeprefix(prefix)
        if suffix != decision and suffix.isascii() and suffix.isdecimal():
            next_allocation[prefix + str(int(suffix) + 1)] = number

    # Past the final known snapshot, a pair alone could also be two research
    # notes. Check the resident's final tick, also looking for an action or
    # retirement correlation when the resident finished unavailable.
    last_unattributed = {}
    for event, decision in correlations.items():
        if (
            decision in next_allocation
            and decision not in decisions
            and event not in references
            and event not in labels
        ):
            last_unattributed[decision] = max(
                last_unattributed.get(decision, 0), _event_number(event, run_id)
            )
    for event, targets in references.items():
        decision = correlations.get(event)
        if (
            decision in decisions
            or decision not in next_allocation
            or event in labels
            or len(targets) != 1
        ):
            continue
        number = _event_number(event, run_id)
        following = f"{run_id}/event/{number + 1}"
        actor = targets[0]
        final = actors[actor]["final_record"]
        if final.get("driver") != "rule":
            continue
        tick_missing = final["last_tick_at"] > last_rule_time.get(actor, 0)
        trailing = tick_missing and (
            final.get("available") is True or last_unattributed.get(decision, 0) > number + 1
        )
        if (
            number > next_allocation[decision]
            and (number < previous or trailing)
            and references.get(following) == targets
            and correlations.get(following) == decision
            and following not in labels
        ):
            raise ValueError(f"missing rule decision for snapshot and selection links: {event}")


def _check_omitted_fields(record, record_id):
    # Check fields on the producer's record, keeping nested diagnostic values
    # such as proposal.parameters and report content opaque.
    if any(record.get(key) is not None for key in ("messages", "input_json", "effective_json")):
        raise ValueError(f"input field present in prompt-omitted record: {record_id}")


def _verify_event_label(label, correlations, references, full):
    event_id = label["event_id"]
    kind = label["event_type"]
    if (
        not is_later_event(kind)
        or correlations.get(event_id) != label["correlation_id"]
        or references.get(event_id, []) != label["entity_refs"]
    ):
        raise ValueError(f"invalid outcome event label: {event_id}")
    payload = label["payload"]
    if not full:
        _check_omitted_fields(payload, event_id)
    if kind == "action.duplicate" or (kind == "action.rejected" and "prior" in payload):
        repeated = RepeatedAction.model_validate(payload)
        accepted = payload["prior"]["disposition"]["accepted"]
        reason = "duplicate" if kind == "action.duplicate" else "identity_conflict"
        if type(accepted) is not bool or repeated.reason != reason:
            raise ValueError(f"repeated action differs from event type: {event_id}")
    elif kind in {"action.accepted", "action.rejected"}:
        model = AcceptedAction if kind == "action.accepted" else RejectedAction
        action = model.model_validate_json(canonical(payload))
        if (
            payload["accepted"] is not action.accepted
            or action.proposal.decision_id != label["correlation_id"]
            or (kind == "action.accepted" and action.action_type != action.proposal.action_type)
        ):
            raise ValueError(f"action label differs from proposal: {event_id}")


def _verify_labels(snapshots, decisions, entities, correlations, references, full):
    labels = {}
    for sid, row in snapshots.items():
        for projection in (row["validation_events"], row["later_outcomes"]["event_labels"]):
            previous = 0
            for label in projection:
                EventLabel.model_validate(label)
                event_id = label["event_id"]
                number = _event_number(event_id, row["run_id"])
                if number <= previous:
                    raise ValueError(f"repeated or reordered event labels: {sid}")
                previous = number
                if event_id in labels:
                    if canonical(labels[event_id]) != canonical(label):
                        raise ValueError(f"contradictory copies of event label: {event_id}")
                else:
                    _verify_event_label(label, correlations, references, full)
                    labels[event_id] = label

    # Rebuild both projections from all retained events. An external proposal
    # may cite one snapshot while correlating with another row's decision.
    validations = defaultdict(set)
    later = defaultdict(set)
    snapshot_order = {
        did: _event_number(row["snapshot_event_id"], row["run_id"])
        for did, row in decisions.items()
    }
    for event_id, label in labels.items():
        payload = label["payload"]
        if label["event_type"] in {"action.accepted", "action.rejected"} and "proposal" in payload:
            sid = payload["proposal"]["snapshot_id"]
            if sid not in snapshots:
                raise ValueError(f"validation event names an unknown snapshot: {event_id}")
            validations[sid].add(event_id)
        related = {label["correlation_id"]}
        related.update(
            entities[ref]["final_record"].get("decision_id") for ref in label["entity_refs"]
        )
        for did in related:
            if (
                did in decisions
                and _event_number(event_id, decisions[did]["run_id"]) > snapshot_order[did]
            ):
                later[did].add(event_id)
    for sid, row in snapshots.items():
        if {e["event_id"] for e in row["validation_events"]} != validations[sid]:
            raise ValueError(f"validation labels differ from proposals citing snapshot: {sid}")
        if {e["event_id"] for e in row["later_outcomes"]["event_labels"]} != later[
            row["decision_id"]
        ]:
            raise ValueError(f"later labels differ from decision and owned-entity links: {sid}")
    return labels


def _verify_attempts(row, req, correlations, linked_sources, event_ids, role_models, full):
    hook = row["hook_outcome"]
    oid = hook["opportunity_id"]
    attempts = row["model_attempts"]
    if not attempts and req.get("prompt_digest") is not None:
        raise ValueError(f"request has a prompt digest without a committed attempt: {oid}")
    identity = (
        "request_id",
        "actor_id",
        "decision_id",
        "snapshot_id",
        "opportunity_id",
        "effective_digest",
    )
    last_number = _event_number(row["snapshot_event_id"], row["run_id"])
    proposal = None
    received = False
    response_wall_time = None
    for ordinal, attempt in enumerate(attempts, 1):
        if attempt["prompt_digest"] != req.get("prompt_digest"):
            raise ValueError(f"attempt prompt digest differs from final request: {oid}")
        settings = (attempt["model"], attempt["model_digest"], canonical(attempt["options"]))
        if role_models.setdefault(row["role"], settings) != settings:
            raise ValueError(f"attempt model or options differ within role: {oid}")
        result = req["attempts"][ordinal - 1]
        responses = attempt["responses"]
        response_ids = attempt["response_event_ids"]
        prompt_id = attempt["prompt_event_id"]
        if not full:
            _check_omitted_fields(attempt["options"], prompt_id)
        prompt_number = _event_number(prompt_id, row["run_id"])
        start_id = f"{row['run_id']}/event/{prompt_number - 1}"
        # In the start transaction, the correlated lifecycle event immediately
        # precedes the unlinked prompt. Its request identity survives omission.
        if (
            prompt_number <= last_number
            or prompt_id in linked_sources
            or correlations.get(start_id) != req["request_id"]
        ):
            raise ValueError(f"prompt event differs from request start: {oid}")
        if len(response_ids) != len(responses) or len(responses) > 1:
            raise ValueError(f"invalid response event references for attempt {ordinal}: {oid}")
        ids = [start_id, prompt_id, *response_ids]
        ingress = [f"{row['run_id']}/event/{prompt_number - 2}"]
        last_number = prompt_number
        if response_ids:
            rid = response_ids[0]
            last_number = _event_number(rid, row["run_id"])
            if last_number <= prompt_number or correlations.get(rid) != req["request_id"]:
                raise ValueError(f"response differs from request or attempt order: {oid}")
            ingress.append(f"{row['run_id']}/event/{last_number - 1}")
        # Every lifecycle start/reply follows an unlinked external.input in
        # that batch. No event may serve twice across these distinct roles.
        ids.extend(ingress)
        if (
            linked_sources.intersection(ingress)
            or len(ids) != len(set(ids))
            or event_ids.intersection(ids)
        ):
            raise ValueError(f"reused attempt event reference: {oid}")
        event_ids.update(ids)
        outcome = result["outcome"]
        if outcome == "response":
            if not responses or responses[0]["wall_inference"] != result["wall_inference"]:
                raise ValueError(f"response differs from attempt outcome: {oid}")
            output_tokens = attempt["options"].get("num_predict")
            if type(output_tokens) is not int or output_tokens <= 0:
                raise ValueError(f"invalid model output budget on committed attempt: {oid}")
            proposal = recorded_model_proposal(req, responses[0], output_tokens)
            if proposal is not None and ordinal < len(attempts):
                raise ValueError(f"retry after a valid model response: {oid}")
            received = True
            response_wall_time = responses[0]["wall_time"]
        elif outcome == "transport_error":
            if responses or result["wall_inference"] is None:
                raise ValueError(f"inconsistent transport error on attempt: {oid}")
            received = True
            response_wall_time = None
        # An in-flight attempt may outlive its request (e.g. expiry). The
        # owner records any late reply without completing the logical attempt.
        elif (
            outcome is not None
            or result["wall_inference"] is not None
            or ordinal != len(attempts)
            or req["status"] not in FINAL
        ):
            raise ValueError(f"invalid unfinished attempt outcome: {oid}")
        if (
            any(attempt[k] != req[k] for k in identity)
            or attempt["attempt"] != ordinal
            or result["attempt"] != ordinal
            or any(
                response[k] != attempt[k] for response in responses for k in (*identity, "attempt")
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
    if (
        received != (req["received_at"] is not None)
        or received != (req["receipt_wall_time"] is not None)
        or (response_wall_time is not None and req["receipt_wall_time"] != response_wall_time)
    ):
        raise ValueError(f"request receipt differs from completed attempts: {oid}")
    return proposal


def _verify_request_cause(row, req, proposal, analysis, correlated_events, sent_inputs):
    rid = req["request_id"]
    finished = req["finished_at"]
    received = req["received_at"]
    final_time = analysis["sim_time"]
    if not req["created_at"] <= finished <= final_time or (
        received is not None and not req["created_at"] <= received <= finished
    ):
        raise ValueError(f"invalid final request timing: {rid}")
    cause = req["fallback_cause"]
    if req["status"] == "fallback":
        attempts = req["attempts"]
        outcome = attempts[-1]["outcome"] if attempts else None
        if cause == "context_budget":
            # The system message and token budget are fixed per role. Any send
            # using these same frozen user bytes establishes that they fit.
            compatible = (req["role"], req["effective_digest"]) not in sent_inputs
        elif cause == "queue_timeout":
            # A failed send can put the request back in the queue. Its next
            # admission may time out before another start.
            compatible = not attempts
            if attempts and outcome is not None and proposal is None:
                attempt = row["model_attempts"][-1]
                reply = attempt["response_event_ids"]
                cutoff = _event_number(
                    reply[0] if reply else attempt["prompt_event_id"], row["run_id"]
                )
                # After the reply there must be a timeout and a final disposition.
                # A transport_error has no projected reply ID, so count it too.
                compatible = sum(n > cutoff for n in correlated_events) >= (2 if reply else 3)
        else:
            # The attempt projection retains transport_error but drops its cause.
            # A counted model response retains enough data to repeat its parse.
            compatible = (
                cause in TRANSPORT_FAILURE_CAUSES
                and received == finished
                and (
                    outcome == "transport_error"
                    or (outcome == "response" and cause == "malformed_output" and proposal is None)
                )
            )
        if not compatible or finished >= req["expires_at"]:
            raise ValueError(f"fallback cause differs from its request attempts: {rid}")
    elif req["status"] == "expired":
        if cause != "simulated_expiry" or (
            req["validated_at"] is None and finished < req["expires_at"]
        ):
            raise ValueError(f"expiry differs from its request disposition: {rid}")
    elif req["status"] == "cancelled":
        cause = req["cancellation_cause"]
        if not cause or (
            cause.startswith("termination:")
            and (cause != f"termination:{analysis['terminal_reason']}" or finished != final_time)
        ):
            raise ValueError(f"cancellation cause differs from its request disposition: {rid}")


def _verify_rule_action(row, final_time):
    rule = row["rule_selection"]
    RuleSelection.model_validate_json(canonical(rule))
    verify_rule_selection(rule, row)
    if row["created_at"] >= final_time:
        return
    # The native action is scheduled in phase four of its creation tick. A
    # competing submission can turn it into a duplicate or a ledger conflict
    # whose event does not carry the originally scheduled proposal.
    events = row["later_outcomes"]["event_labels"]
    at_selection = [
        e
        for e in events
        if e["sim_time"] == row["created_at"] and e["correlation_id"] == row["decision_id"]
    ]
    if any(
        e["event_type"] in {"action.rejected", "action.duplicate"} and "prior" in e["payload"]
        for e in at_selection
    ):
        return
    candidates = [
        e["payload"]["proposal"]
        for e in at_selection
        if e["event_type"] in {"action.accepted", "action.rejected"}
        and e["payload"]["proposal"]["request_id"] == row["decision_id"]
        and e["payload"]["proposal"]["actor_id"] == row["actor_id"]
    ]
    if len(candidates) == 1 and canonical(candidates[0]) != canonical(rule["proposal"]):
        raise ValueError(f"rule selection differs from its validated action: {row['snapshot_id']}")


def verify_decisions(rows, entities, links, analysis, full):
    participation = analysis["inference"]
    roles = participation["actor_roles"]
    opportunities = participation["opportunity_links"]
    opps = _unique(opportunities, "opportunity_id")
    actors = _unique(entities, "entity_id")
    correlations, reference_sources, references = _verify_links(links, actors, analysis["run_id"])
    if not full:
        for actor, row in actors.items():
            _check_omitted_fields(row["final_record"], actor)
        for evidence in analysis["terminal_evidence"]:
            if isinstance(evidence, dict):
                _check_omitted_fields(evidence, analysis["run_id"])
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
    snapshots = _unique(rows, "snapshot_id")
    decisions = _unique(rows, "decision_id")
    labels = _verify_labels(snapshots, decisions, actors, correlations, references, full)
    _verify_snapshot_links(rows, actors, correlations, references, labels, analysis["run_id"])
    event_ids = _unique(rows, "snapshot_event_id").keys() | labels.keys() | reference_sources
    linked_sources = reference_sources | correlations.keys()
    requests = {}
    requests_by_actor = defaultdict(list)
    proposals = {}
    role_models = {}
    skipped = set()
    recorded_order = []
    binding = next((row["hook_outcome"]["binding"] for row in rows if row["hook_outcome"]), None)
    owned = {}
    for entity in actors.values():
        record = entity["final_record"]
        if "decision_id" in record:
            owned.setdefault(record["decision_id"], {})[record["id"]] = record
    for row in rows:
        sid = row["snapshot_id"]
        actor = row["actor_id"]
        req = row["later_outcomes"]["inference_disposition"]
        hook = row["hook_outcome"]
        attempts = row["model_attempts"]
        facts = row["later_outcomes"]
        if _unique(facts["decision_owned_final_entities"], "id") != owned.get(
            row["decision_id"], {}
        ):
            raise ValueError(f"decision-owned entities differ from final records: {sid}")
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
            _verify_rule_action(row, analysis["sim_time"])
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
            if (
                req
                or attempts
                or op["request_id"] is not None
                or op["disposition"] != "hook_skipped"
                or facts["decision_owned_final_entities"]
                or any(e["correlation_id"] != row["decision_id"] for e in facts["event_labels"])
                or any(e["event_type"] != "action.rejected" for e in row["validation_events"])
            ):
                raise ValueError(f"model activity or effect on skipped decision: {sid}")
            skipped.add(row["decision_id"])
            continue
        if (
            hook["disposition"] not in INFER
            or op["disposition"] != "admitted"
            or not req
            or req["request_id"] != op["request_id"]
            or req["request_id"] in requests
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
        requests[req["request_id"]] = req
        requests_by_actor[actor].append(req)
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
            pending=int(req["status"] not in FINAL),
        )
        proposals[req["request_id"]] = _verify_attempts(
            row, req, correlations, linked_sources, event_ids, role_models, full
        )
    if recorded_order != [
        op["opportunity_id"]
        for op in opportunities
        if op["disposition"] in {"admitted", "hook_skipped"}
    ]:
        raise ValueError("missing or reordered hook outcomes")
    # A submitted proposal can name a future decision and an older snapshot.
    # Its rejection then lives on a different row from the later duplicate.
    ordered_labels = sorted(
        labels.values(), key=lambda label: _event_number(label["event_id"], analysis["run_id"])
    )
    verify_skipped_action_events(
        label for label in ordered_labels if label["correlation_id"] in skipped
    )
    winners = verify_action_dispositions(
        ordered_labels, snapshots, requests, skipped, run_id=analysis["run_id"]
    )
    request_events = defaultdict(list)
    for event_id, target in correlations.items():
        if target in requests:
            request_events[target].append(_event_number(event_id, analysis["run_id"]))
    sent_inputs = {
        (req["role"], req["effective_digest"]) for req in requests.values() if req["attempts"]
    }
    for rid, req in requests.items():
        proposal = proposals[rid]
        row = snapshots[req["snapshot_id"]]
        _verify_request_cause(row, req, proposal, analysis, request_events[rid], sent_inputs)
        verify_model_action(
            req,
            proposal,
            winners.get(rid),
            row["later_outcomes"]["event_labels"],
            analysis["sim_time"],
            analysis["terminal_reason"],
        )

    def check(stats, expected, key, group_requests):
        for name in stats["counts"]:
            if stats["counts"][name] != expected[name]:
                raise ValueError(
                    f"participation {name} differs from decisions/opportunities: {key}"
                )
        for name, value in participation_rates(expected).items():
            if stats["rates"][name] != value:
                raise ValueError(f"participation rate {name} differs from verified counts: {key}")
        for name, causes in participation_causes(group_requests).items():
            if stats[name] != causes:
                raise ValueError(f"participation {name} differs from request causes: {key}")

    for actor, count in counts.items():
        check(participation["actors"][actor], count, actor, requests_by_actor[actor])
    if set(participation["roles"]) != {"mayor", "resident"}:
        raise ValueError("missing inference role")
    for role, stats in participation["roles"].items():
        total = sum((count for actor, count in counts.items() if roles[actor] == role), Counter())
        check(stats, total, role, (req for req in requests.values() if req["role"] == role))


def verify_role_inputs(rows, committed):
    """Check the joins that survive prompt omission, including roles with zero attempts."""
    from .ollama import check_provider

    roles = committed["roles"]
    if set(roles) != {"mayor", "resident"}:
        raise ValueError("export requires a binding for both roles")
    assets = {"map": committed["map"], **roles}
    revision = digest(
        {
            "format_version": committed["schema_version"],
            "configuration_sha256": committed["configuration_sha256"],
            "references": {key: value["reference"] for key, value in assets.items()},
            "sha256": {
                "toml": committed["toml_sha256"],
                **{key: value["sha256"] for key, value in assets.items()},
            },
        }
    )
    if revision != committed["revision_sha256"]:
        raise ValueError("role or map references differ from the frozen revision")
    for role, binding in roles.items():
        proof = binding["verification"]
        if (
            proof["endpoint"] != binding["endpoint"]
            or proof["model"] != binding["model"]
            or proof["digest"] != binding["model_digest"]
        ):
            raise ValueError(f"{role} model selection differs from preflight")
        if proof["status"] == "unprobed":
            if role == "mayor" or proof["catalog"]:
                raise ValueError(f"{role} verification status contradicts preflight")
        elif proof["catalog"].get(proof["model"]) != proof["digest"] or set(
            proof["catalog"].values()
        ) != {proof["digest"]}:
            raise ValueError(f"{role} catalog does not prove its selected model")
    for row in rows:
        binding = roles[row["role"]]
        req = row["later_outcomes"]["inference_disposition"]
        if req and binding["verification"]["status"] != "verified":
            raise ValueError(f"unprobed role admitted for inference: {row['snapshot_id']}")
        for attempt in row["model_attempts"]:
            if (
                attempt["instruction_sha256"] != binding["sha256"]
                or attempt["model"] != binding["model"]
                or attempt["endpoint"] != binding["endpoint"]
                or attempt["model_digest"] != binding["model_digest"]
                or attempt["messages"] is not None
                and text_digest(attempt["messages"][0]["content"]) != binding["sha256"]
            ):
                raise ValueError(f"attempt differs from role binding: {row['snapshot_id']}")
            result = req["attempts"][attempt["attempt"] - 1]
            if result["outcome"] in {"response", "transport_error"}:
                check_provider(
                    binding["verification"],
                    {
                        "kind": result["outcome"],
                        "provider": result["provider"],
                        "cause": result.get("transport_cause"),
                    },
                )
                if result["outcome"] == "response" and any(
                    response["provider"] != result["provider"] for response in attempt["responses"]
                ):
                    raise ValueError("provider mismatch in reply and attempt result")
