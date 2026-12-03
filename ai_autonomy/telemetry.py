"""Per-actor inference accounting with explicit denominators and latency samples."""

from __future__ import annotations

import math
from collections import Counter
from datetime import datetime
from itertools import pairwise
from statistics import median


def distribution(values) -> dict:
    values = sorted(values)
    return {
        "count": len(values),
        "median": median(values) if values else None,
        "p95": values[math.ceil(0.95 * len(values)) - 1] if values else None,
        "maximum": max(values) if values else None,
    }


def rate(numerator: int, denominator: int, name: str) -> dict:
    return {
        "numerator": numerator,
        "denominator": denominator,
        "denominator_name": name,
        "rate": numerator / denominator if denominator else None,
    }


def participation_rates(counts: dict) -> dict:
    eligible = counts["eligible"]
    admitted = counts["admitted"]
    return {
        **{
            name: rate(counts[name], eligible, "all_eligible_opportunities")
            for name in (
                "timely_validation",
                "technical_loss",
                "admitted",
                "accepted_effectful",
                "accepted_no_action",
                "domain_rejected",
            )
        },
        "started": rate(counts["started"], admitted, "admitted_requests"),
        "completed": rate(counts["completed_responses"], admitted, "admitted_requests"),
    }


def participation_causes(requests) -> dict:
    """Count the recorded causes for one actor or role's requests."""
    cancellations, fallbacks = Counter(), Counter()
    for request in requests:
        if cause := request["cancellation_cause"]:
            cancellations[cause] += 1
        if cause := request["fallback_cause"]:
            fallbacks[cause] += 1
    return {"cancellation_by_cause": dict(cancellations), "fallback_by_cause": dict(fallbacks)}


def summarize_inference(
    state,
    records: list[dict] | None = None,
    *,
    window_start: int | None = None,
    window_end: int | None = None,
) -> dict:
    """Summarize logical state; optional audit records supply actual commit wall times.

    Scanning is an export/analysis operation, never part of the owner pump. Missing
    wall samples remain null instead of silently fabricated zero durations.
    """
    data = state.data["inference"] if hasattr(state, "data") else state["data"]["inference"]
    now = state.sim_time if hasattr(state, "sim_time") else state["sim_time"]
    observed_until = now
    opportunities = [
        op
        for op in data["opportunities"]
        if (window_start is None or op["at"] >= window_start)
        and (window_end is None or op["at"] < window_end)
    ]
    selected = {op["opportunity_id"] for op in opportunities}
    requests = {
        key: req for key, req in data["requests"].items() if req["opportunity_id"] in selected
    }
    if window_end is not None:
        now = min(now, window_end)
    disposition_wall = {
        record.get("correlation_id"): record["wall_time"]
        for record in records or []
        if record["event_type"] == "inference.disposition"
    }

    def group(actor_ids):
        opps = [op for op in opportunities if op["actor_id"] in actor_ids]
        reqs = [req for req in requests.values() if req["actor_id"] in actor_ids]
        eligible = [op for op in opps if op["eligible"]]
        counters = Counter(op["disposition"] for op in opps)
        timely = [req for req in reqs if req["timely_validation"]]
        effectful = [
            req
            for req in reqs
            if req["status"] == "accepted" and req.get("model_action") != "no_action"
        ]
        noactions = [
            req
            for req in reqs
            if req["status"] == "accepted" and req.get("model_action") == "no_action"
        ]
        rejected = [req for req in reqs if req["status"] == "domain_rejected"]
        losses = {op["opportunity_id"] for op in opps if op["disposition"] == "overload_rejected"}
        losses.update(req["opportunity_id"] for req in reqs if req["technical_loss"])
        completed = [req for req in reqs if req["completed_responses"]]
        started = [req for req in reqs if req["attempts"]]
        attempts = [attempt for req in reqs for attempt in req["attempts"]]
        wall_commit = []
        for req in reqs:
            if (
                req.get("receipt_wall_time")
                and req["request_id"] in disposition_wall
                and req["validated_at"] is not None
            ):
                wall_commit.append(
                    max(
                        0.0,
                        (
                            datetime.fromisoformat(disposition_wall[req["request_id"]])
                            - datetime.fromisoformat(req["receipt_wall_time"])
                        ).total_seconds(),
                    )
                )
        ages = {
            name: [req[field] - req["created_at"] for req in reqs if req[field] is not None]
            for name, field in [
                ("receipt", "received_at"),
                ("validation", "validated_at"),
                ("commit", "committed_at"),
            ]
        }
        gap_seconds = []
        gap_cadences = []
        for actor_id in actor_ids:
            own = [op for op in opps if op["actor_id"] == actor_id]
            groups = []
            current = []
            for opportunity in own:
                if opportunity["eligible"]:
                    current.append(opportunity)
                elif current:
                    groups.append((current, opportunity["at"]))
                    current = []
            if current:
                groups.append((current, now))
            for window, end in groups:
                start = window[0]["at"]
                times = sorted(
                    req["validated_at"]
                    for req in timely
                    if req["actor_id"] == actor_id and start <= req["validated_at"] <= end
                )
                points = [start, *times, end]
                gap = max((b - a for a, b in pairwise(points)), default=0)
                gap_seconds.append(gap)
                gap_cadences.append(gap / window[0]["cadence_seconds"])
        counts = {
            "opportunities": len(opps),
            "eligible": len(eligible),
            "world_unavailable": counters["world_unavailable"],
            "busy": counters["busy"],
            "overload_rejected": counters["overload_rejected"],
            "admitted": len(reqs),
            "started": len(started),
            "attempts": len(attempts),
            "completed_responses": len(completed),
            "raw_attempt_responses": sum(req["completed_responses"] for req in reqs),
            "timely_validation": len(timely),
            "accepted_effectful": len(effectful),
            "accepted_no_action": len(noactions),
            "domain_rejected": len(rejected),
            "technical_loss": len(losses),
            "technical_expiry": sum(req["status"] == "expired" for req in reqs),
            "pending": sum(
                req["status"]
                not in {"accepted", "domain_rejected", "fallback", "expired", "cancelled"}
                for req in reqs
            ),
        }
        if "hook_contract" in data:
            counts.update(
                hook_evaluations=sum(
                    op.get("hook_disposition") in {"bound_raw", "transformed", "skipped", "failed"}
                    for op in opps
                ),
                hook_skips=counters["hook_skipped"],
                hook_failures=counters["hook_failed"],
            )
        return {
            "counts": counts,
            "rates": participation_rates(counts),
            **participation_causes(reqs),
            "wall_seconds": {
                "queue_wait": distribution(attempt["wall_queue_wait"] for attempt in attempts),
                "inference": distribution(
                    attempt["wall_inference"]
                    for attempt in attempts
                    if attempt["wall_inference"] is not None
                ),
                "commit_wait": distribution(wall_commit),
            },
            "simulated_age_seconds": {name: distribution(values) for name, values in ages.items()},
            "maximum_gap_seconds": max(gap_seconds, default=0),
            "maximum_gap_cadences": max(gap_cadences, default=0),
        }

    actors = {actor_id: group({actor_id}) for ids in data["actors"].values() for actor_id in ids}
    roles = {role: group(set(ids)) for role, ids in data["actors"].items()}
    return {
        "schema_version": "2.0.0" if "hook_contract" in data else "1.0.0",
        "record_type": "inference_participation",
        "profile_id": data["settings"]["profile_id"],
        "profile_version": data["settings"]["profile_version"],
        "qualification": data["settings"]["qualification"],
        "sim_time": now,
        "degraded": data["degraded"],
        "actors": actors,
        "actor_roles": {actor: role for role, ids in data["actors"].items() for actor in ids},
        "roles": roles,
        "latency_percentile": "nearest-rank",
        "window": {
            "start_inclusive": window_start,
            "end_exclusive": window_end,
            "outcomes_observed_until": observed_until,
        },
        "wall_commit_source": "audit UTC receipt-to-disposition"
        if records is not None
        else "not supplied",
        "opportunity_links": [
            {
                **(
                    {
                        k: op.get(k)
                        for k in ("actor_id", "role", "at", "eligible", "hook_disposition")
                    }
                    if "hook_contract" in data
                    else {}
                ),
                "opportunity_id": op["opportunity_id"],
                "request_id": op["request_id"],
                "disposition": op["disposition"],
            }
            for op in opportunities
        ],
    }


def assess_candidate(report: dict, settings, *, minimum_opportunities: int = 20) -> dict:
    """Apply the plan's proposed candidate gates; this does not confer M10 support."""
    failures = []
    role_for = report["actor_roles"]
    for actor_id, stats in report["actors"].items():
        role = role_for.get(actor_id, "resident")
        role_settings = getattr(settings, role)
        checks = {
            "window": stats["counts"]["eligible"] >= minimum_opportunities,
            "resolved_window": stats["counts"]["pending"] == 0,
            "timely": (stats["rates"]["timely_validation"]["rate"] or 0) >= 0.8,
            "loss": stats["rates"]["technical_loss"]["rate"] is not None
            and stats["rates"]["technical_loss"]["rate"] <= 0.1,
            "gap": stats["maximum_gap_cadences"] <= 5,
            "age": stats["simulated_age_seconds"]["validation"]["p95"] is not None
            and stats["simulated_age_seconds"]["validation"]["p95"]
            <= 0.8 * role_settings.expiry_seconds,
            "queue": stats["wall_seconds"]["queue_wait"]["p95"] is not None
            and stats["wall_seconds"]["queue_wait"]["p95"]
            <= role_settings.expiry_seconds / (2 * settings.playback_max),
        }
        failures.extend(
            {"actor_id": actor_id, "criterion": name}
            for name, passed in checks.items()
            if not passed
        )
    for role, stats in report["roles"].items():
        if stats["counts"]["eligible"] and (
            (stats["rates"]["timely_validation"]["rate"] or 0) < 0.8
            or (stats["rates"]["technical_loss"]["rate"] or 0) > 0.1
        ):
            failures.append({"role": role, "criterion": "aggregate_participation"})
    return {
        "candidate_pass": not failures and bool(report["actors"]),
        "failures": failures,
        "status": "M7a candidate evidence only; M7/M10 qualification remains required",
    }
