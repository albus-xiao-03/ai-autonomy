"""Independent civic processes and exact, deadline-first removal predicates."""

from __future__ import annotations

import math
from typing import Annotated

from pydantic import Field

from .observations import create_report
from .runtime import NonNegativeInt, PositiveFloat, PositiveInt, Score, Settings

BasisPoints = Annotated[int, Field(gt=0, le=10_000)]


class CivicSettings(Settings):
    petition_basis_points: BasisPoints = 2_000
    vote_seconds: PositiveInt = 86_400
    quorum_basis_points: BasisPoints = 5_000
    protest_basis_points: BasisPoints = 3_000
    protest_seconds: PositiveInt = 21_600
    protest_authority_max: Score = 20.0
    attendance_radius_meters: PositiveFloat = 40.0
    force_minimum_participants: PositiveInt = 3
    force_base_resistance: NonNegativeInt = 2
    force_control_seconds: PositiveInt = 300
    notice_delay_seconds: PositiveInt = 5


def threshold(population: int, basis_points: int) -> int:
    """Ceiling integer counts; an empty electorate never qualifies."""
    return max(1, (population * basis_points + 9_999) // 10_000)


def eligible(state, resident_id: str) -> bool:
    actor = state.entities.get(resident_id, {})
    return bool(
        actor.get("kind") == "resident"
        and not actor.get("removed")
        and actor.get("civic_eligible")
        and actor.get("health", 0) > 0
    )


def attendees(state, process: dict, settings: CivicSettings) -> list[str]:
    site = state.entities.get(process["location_id"], {})
    if site.get("removed") or not site.get("civic_entry_access", site.get("access", False)):
        return []
    present = []
    for actor_id in sorted(set(process["participants"]) & set(process["electorate"])):
        actor = state.entities[actor_id]
        if (
            eligible(state, actor_id)
            and actor.get("available")
            and actor["health"] >= 20
            and actor["node_id"] == process["node_id"]
            and actor.get("activity") == {"type": "civic", "process_id": process["id"]}
            and math.hypot(
                actor["position"]["x"] - site["position"]["x"],
                actor["position"]["z"] - site["position"]["z"],
            )
            <= settings.attendance_radius_meters
        ):
            present.append(actor_id)
    return present


def force_resistance(state, process: dict, settings: CivicSettings) -> int:
    # Only physically present, operational police add resistance. No mayor veto
    # or remote dispatch assignment is created by a civic process.
    site = state.entities[process["location_id"]]
    return settings.force_base_resistance + sum(
        unit.get("staffing", 0)
        for unit in state.entities.values()
        if unit["kind"] == "unit"
        and unit.get("service") == "PD"
        and not unit.get("removed")
        and unit.get("available")
        and unit.get("funded", True)
        and unit.get("node_id") == process["node_id"]
        and math.hypot(
            unit["position"]["x"] - site["position"]["x"],
            unit["position"]["z"] - site["position"]["z"],
        )
        <= settings.attendance_radius_meters
    )


def register_civic(engine, settings: CivicSettings) -> None:
    def processes(state):
        return [state.entities[pid] for pid in state.data.get("civic_process_ids", [])]

    def qualified(state, process):
        present = attendees(state, process, settings)
        if process["category"] == "protest":
            authority = state.entities[state.data["mayor_id"]]["authority"]
            return (
                bool(process["electorate"])
                and len(present)
                >= threshold(len(process["electorate"]), settings.protest_basis_points)
                and authority <= settings.protest_authority_max,
                present,
            )
        site = state.entities[process["location_id"]]
        resistance = force_resistance(state, process, settings)
        return (
            process["location_id"] == state.data["server_id"]
            and not site.get("removed")
            and site.get("damage", 0) < 100
            and len(present) >= settings.force_minimum_participants
            and len(present) > resistance,
            present,
        )

    def notify(tx, process):
        # An independent civic registry publishes the election notice. This
        # channel represents paper/public notices, not the mayor's computer.
        create_report(
            tx,
            "civic_registry",
            list(process["electorate"]),
            "civic_notice",
            {
                key: process.get(key)
                for key in (
                    "category",
                    "status",
                    "location_id",
                    "node_id",
                    "vote_open",
                    "vote_close",
                )
            }
            | {"process_id": process["id"]},
            known_ids=[process["id"], process["location_id"]],
            confidence="confirmed",
            delay=settings.notice_delay_seconds,
        )

    def update(tx):
        blocked_sites = set()
        for process in processes(tx.state):
            if process["status"] in {"closed", "failed", "succeeded"}:
                continue
            if process["category"] == "petition":
                if process["status"] == "organizing":
                    supporters = [
                        rid
                        for rid in set(process["supporters"])
                        if rid in process["electorate"] and eligible(tx.state, rid)
                    ]
                    minimum = threshold(len(process["electorate"]), settings.petition_basis_points)
                    if process["electorate"] and len(supporters) >= minimum:
                        process.update(
                            status="voting",
                            vote_open=tx.state.sim_time,
                            vote_close=tx.state.sim_time + settings.vote_seconds,
                            petition_count=len(supporters),
                        )
                        tx.schedule(
                            process["vote_close"],
                            1,
                            "civic.deadline",
                            {"process_id": process["id"]},
                            f"10:{process['id']}",
                        )
                        tx.emit("civic.vote_opened", dict(process), entity_refs=[process["id"]])
                        notify(tx, process)
                continue
            timer = (
                "qualification_started_at"
                if process["category"] == "protest"
                else "control_started_at"
            )
            duration = (
                settings.protest_seconds
                if process["category"] == "protest"
                else settings.force_control_seconds
            )
            qualifies, present = qualified(tx.state, process)
            if present and (
                process["category"] == "force"
                and qualifies
                or process["category"] == "protest"
                and len(present)
                >= threshold(len(process["electorate"]), settings.protest_basis_points)
            ):
                blocked_sites.add(process["location_id"])
            old_present = process.get("present_ids", [])
            process["present_ids"] = present
            process["required_count"] = (
                threshold(len(process["electorate"]), settings.protest_basis_points)
                if process["category"] == "protest"
                else max(
                    settings.force_minimum_participants,
                    force_resistance(tx.state, process, settings) + 1,
                )
            )
            if present != old_present:
                tx.emit(
                    "civic.attendance",
                    {
                        "process_id": process["id"],
                        "present_ids": present,
                        "required_count": process["required_count"],
                    },
                    entity_refs=[process["id"], *present],
                )
            if qualifies and process[timer] is None:
                process[timer] = tx.state.sim_time
                process.update(status="active", due_at=tx.state.sim_time + duration)
                tx.schedule(
                    process["due_at"],
                    1,
                    "civic.deadline",
                    {"process_id": process["id"]},
                    f"10:{process['id']}",
                )
                tx.emit(
                    "civic.interval_started",
                    {
                        "process_id": process["id"],
                        "category": process["category"],
                        "start": process[timer],
                        "due_at": process["due_at"],
                        "participants": present,
                    },
                    entity_refs=[process["id"], *present],
                )
            elif not qualifies and process[timer] is not None:
                tx.emit(
                    "civic.interval_reset",
                    {
                        "process_id": process["id"],
                        "prior_start": process[timer],
                        "at": tx.state.sim_time,
                        "category": process["category"],
                    },
                    entity_refs=[process["id"]],
                )
                process[timer] = None
                process.update(status="organizing", due_at=None)
        changed = False
        for site in tx.state.entities.values():
            if site["kind"] != "building":
                continue
            blocked = site["id"] in blocked_sites
            if bool(site.get("civic_access_blocked")) != blocked:
                site["civic_access_blocked"] = blocked
                tx.emit(
                    "civic.access_changed",
                    {"site_id": site["id"], "blocked": blocked},
                    entity_refs=[site["id"]],
                )
                changed = True
        if changed:
            refresh = getattr(engine, "infrastructure_refresh", None)
            if refresh:
                refresh(tx)

    def vote_result(process):
        ballots = {
            rid: remove for rid, remove in process["votes"].items() if rid in process["electorate"]
        }
        turnout, yes = len(ballots), sum(value is True for value in ballots.values())
        quorum = threshold(len(process["electorate"]), settings.quorum_basis_points)
        return {
            "turnout": turnout,
            "remove_votes": yes,
            "quorum": quorum,
            "passed": bool(process["electorate"]) and turnout >= quorum and 2 * yes > turnout,
        }

    def causes(state, now, mode):
        # Positive durations settle ONLY in the barrier. Immediate checks never
        # mature an interval from a later transaction at its displayed deadline.
        if mode != "deadline":
            return []
        results = []
        for process in processes(state):
            category = process["category"]
            if category == "petition":
                if process["status"] != "voting" or process["vote_close"] > now:
                    continue
                result = vote_result(process)
                if not result["passed"]:
                    continue
                participants = sorted(process["votes"])
                extra = {
                    "vote_open": process["vote_open"],
                    "vote_close": process["vote_close"],
                    **result,
                }
            else:
                timer = (
                    "qualification_started_at" if category == "protest" else "control_started_at"
                )
                start = process[timer]
                duration = (
                    settings.protest_seconds
                    if category == "protest"
                    else settings.force_control_seconds
                )
                if start is None or start + duration > now:
                    continue
                qualifies, participants = qualified(state, process)
                if not qualifies:
                    continue
                extra = {
                    "continuous_since": start,
                    "duration_seconds": duration,
                    "required_count": process["required_count"],
                    "citizen_caused": True,
                }
            book = state.data.get("treasury", {})
            results.append(
                {
                    "method": "vote" if category == "petition" else category,
                    "process_id": process["id"],
                    "effective_at": now,
                    "participants": participants,
                    "electorate_count": len(process["electorate"]),
                    "authority": state.entities[state.data["mayor_id"]]["authority"],
                    "cash_cents": book.get("cash_cents"),
                    "committed_cents": sum(book.get("reservations", {}).values()),
                    "complaint_ids": list(process["complaint_ids"]),
                    "awareness_report_ids": list(process["awareness_report_ids"]),
                    **extra,
                }
            )
        return results

    def deadline(tx, payload):
        process = tx.state.entities[payload["process_id"]]
        # Successful results already terminated atomically before this handler.
        if (
            process["category"] == "petition"
            and process["status"] == "voting"
            and process["vote_close"] <= tx.state.sim_time
        ):
            process.update(
                status="failed", result=vote_result(process), closed_at=tx.state.sim_time
            )
            for actor_id in process["electorate"]:
                actor = tx.state.entities[actor_id]
                actor["civic_state"]["memberships"].pop(process["id"], None)
                if actor.get("activity") == {"type": "civic", "process_id": process["id"]}:
                    actor["activity"] = {"type": "idle"}
            tx.emit(
                "civic.vote_closed",
                {"process_id": process["id"], **process["result"]},
                entity_refs=[process["id"]],
            )
            notify(tx, process)

    # Publish civic access changes before residents check their active approaches.
    engine.state_change_hooks.insert(0, update)
    engine.removal_evaluators.append(causes)
    engine.register("civic.deadline", deadline)
