"""Civilian policy lifecycle, delayed reports and funded public communication."""

from __future__ import annotations

from typing import Literal

from .actions import ActionParameters, ActionRejected
from .finance import (
    FinanceSettings,
    available_funds,
    change_authority,
    fiscal_report,
    operating_costs,
    pay,
    release,
    reserve,
    treasury,
)
from .observations import create_report, query_records
from .runtime import NonNegativeInt, PositiveInt, Score, Settings


class GovernmentSettings(Settings):
    enactment_seconds: PositiveInt = 120
    evaluation_seconds: PositiveInt = 600
    policy_duration_seconds: PositiveInt = 86_400
    enactment_cost_cents: NonNegativeInt = 2_500
    simultaneous_enactments: PositiveInt = 2
    minimum_authority: Score = 10.0
    communication_delay_seconds: PositiveInt = 5
    maintenance_cents_per_point: PositiveInt = 10_000


class PolicyParameters(ActionParameters):
    policy_type: Literal["tax", "service", "maintenance", "relief"]
    amount_cents: NonNegativeInt
    complaint_ids: tuple[str, ...] = ()
    reason: str


class AmendPolicyParameters(PolicyParameters):
    policy_id: str


class RepealPolicyParameters(ActionParameters):
    policy_id: str
    reason: str


class CommunicateParameters(ActionParameters):
    message: str
    audience: Literal["city", "neighborhood"] = "city"


class ReportRequestParameters(ActionParameters):
    department: Literal["fiscal", "service", "dispatch", "camera"]
    target_id: str | None = None


def _average_satisfaction(state) -> float:
    scores = [
        e["satisfaction"]
        for e in state.entities.values()
        if e["kind"] == "resident" and not e.get("removed")
    ]
    return sum(scores) / len(scores) if scores else 0.0


def register_government(engine, settings: GovernmentSettings, finance: FinanceSettings):
    def announce(tx, policy, transition):
        create_report(
            tx,
            "civil_departments",
            [tx.state.data["mayor_id"]],
            "policy_status",
            {
                "policy_id": policy["id"],
                "policy_type": policy["policy_type"],
                "status": policy["status"],
                "transition": transition,
                "amount_cents": policy["amount_cents"],
                "complaint_ids": policy["complaint_ids"],
            },
            known_ids=[policy["id"], *policy["complaint_ids"]],
            confidence="confirmed",
            delay=settings.communication_delay_seconds,
        )

    def policy(tx, proposal, parameters, replaces=None):
        mayor = tx.state.entities[proposal.actor_id]
        if mayor["authority"] < settings.minimum_authority:
            raise ActionRejected(
                "authority_insufficient", "civil execution authority is insufficient"
            )
        if not parameters.reason.strip() or len(parameters.reason) > 2000:
            raise ActionRejected("invalid_reason", "policy requires a bounded explanation")
        if len(parameters.complaint_ids) != len(set(parameters.complaint_ids)):
            raise ActionRejected("duplicate_complaint", "complaint references must be unique")
        for complaint_id in parameters.complaint_ids:
            complaint = tx.state.entities.get(complaint_id)
            if (
                complaint_id not in proposal.targets
                or not complaint
                or complaint["kind"] != "complaint"
            ):
                raise ActionRejected(
                    "invalid_complaint", "policy requires known declared complaints"
                )
        if parameters.policy_type == "tax" and parameters.amount_cents > finance.maximum_tax_cents:
            raise ActionRejected("tax_bound", "tax exceeds the configured per-resident bound")
        if parameters.policy_type == "service" and parameters.amount_cents > sum(
            operating_costs(tx.state, finance).values()
        ):
            raise ActionRejected("capacity_bound", "operating allocation exceeds modeled capacity")
        if parameters.policy_type == "relief" and not any(
            e["kind"] == "resident" and not e.get("removed") and e.get("health", 0) > 0
            for e in tx.state.entities.values()
        ):
            raise ActionRejected("no_recipients", "relief requires living household recipients")
        if (
            sum(
                e["kind"] == "policy" and e.get("status") == "scheduled"
                for e in tx.state.entities.values()
            )
            >= settings.simultaneous_enactments
        ):
            raise ActionRejected(
                "department_capacity", "civil departments are at enactment capacity"
            )
        cost = settings.enactment_cost_cents + (
            parameters.amount_cents if parameters.policy_type != "tax" else 0
        )
        if cost > available_funds(tx.state):
            raise ActionRejected("insufficient_funds", "policy implementation is not funded")
        policy_id = tx.state.add_entity(
            "policy",
            policy_type=parameters.policy_type,
            amount_cents=parameters.amount_cents,
            complaint_ids=list(parameters.complaint_ids),
            reason=parameters.reason,
            status="proposed",
            proposed_at=tx.state.sim_time,
            actor_id=proposal.actor_id,
            decision_id=proposal.decision_id,
            cost_cents=cost,
            replaces=replaces,
            intended_outcome={
                "tax": "sustainable_receipts",
                "service": "operating_capacity",
                "maintenance": "infrastructure_resilience",
                "relief": "household_affordability",
            }[parameters.policy_type],
            baseline_satisfaction=_average_satisfaction(tx.state),
            baseline_shortfall=treasury(tx.state)["shortfall_cents"],
            evaluation=None,
        )
        entity = tx.state.entities[policy_id]
        for status in ("proposed", "validated"):
            entity["status"] = status
            tx.emit(
                "policy." + status,
                dict(entity),
                entity_refs=[policy_id, *parameters.complaint_ids],
                correlation_id=proposal.decision_id,
            )
        reserve(tx, policy_id, cost, "policy.implementation", policy_id)
        entity["status"] = "funded"
        tx.emit(
            "policy.funded",
            {"policy_id": policy_id, "committed_cents": cost},
            entity_refs=[policy_id],
        )
        entity.update(
            status="scheduled", effective_at=tx.state.sim_time + settings.enactment_seconds
        )
        tx.state.data.setdefault("policy_ids", []).append(policy_id)
        tx.schedule(
            entity["effective_at"],
            3,
            "policy.activate",
            {"policy_id": policy_id},
            f"35:{policy_id}",
        )
        announce(tx, entity, "scheduled")

    def amend(tx, proposal, parameters):
        prior = tx.state.entities.get(parameters.policy_id)
        if (
            parameters.policy_id not in proposal.targets
            or not prior
            or prior["kind"] != "policy"
            or prior["status"] != "active"
        ):
            raise ActionRejected("inactive_policy", "only a known active policy can be amended")
        if prior["policy_type"] != parameters.policy_type:
            raise ActionRejected("policy_type_mismatch", "amendment must retain policy type")
        policy(tx, proposal, parameters, replaces=prior["id"])

    def deactivate(tx, entity, status):
        if entity["status"] in {"expired", "repealed"}:
            return
        entity.update(status=status, ended_at=tx.state.sim_time)
        if entity["id"] in treasury(tx.state)["reservations"]:
            release(tx, entity["id"], "policy." + status)
        kind = entity["policy_type"]
        if tx.state.data.get("active_policy_by_type", {}).get(kind) == entity["id"]:
            tx.state.data["active_policy_by_type"].pop(kind)
            if kind == "tax":
                treasury(tx.state)["tax_per_resident_cents"] = finance.tax_per_resident_cents
            elif kind == "service":
                treasury(tx.state)["operating_budget_cents"] = sum(
                    operating_costs(tx.state, finance).values()
                )
        # Relief already paid and completed resilience are sunk physical effects.
        tx.emit("policy." + status, {"policy_id": entity["id"]}, entity_refs=[entity["id"]])
        announce(tx, entity, status)

    def repeal(tx, proposal, parameters):
        entity = tx.state.entities.get(parameters.policy_id)
        if (
            parameters.policy_id not in proposal.targets
            or not entity
            or entity["kind"] != "policy"
            or entity["status"] not in {"active", "scheduled"}
        ):
            raise ActionRejected("inactive_policy", "policy is not currently repealable")
        if not parameters.reason.strip():
            raise ActionRejected("missing_reason", "repeal requires an explanation")
        deactivate(tx, entity, "repealed")

    def activate(tx, payload):
        entity = tx.state.entities[payload["policy_id"]]
        if entity["status"] != "scheduled":
            return
        mayor = tx.state.entities[tx.state.data["mayor_id"]]
        if (
            mayor["authority"] < settings.minimum_authority
            or tx.state.data.get("service_level", 1) < 0.25
        ):
            entity["effective_at"] = tx.state.sim_time + settings.enactment_seconds
            tx.emit(
                "policy.execution_deferred",
                {"policy_id": entity["id"], "reason": "civil_capacity"},
                entity_refs=[entity["id"]],
            )
            tx.schedule(entity["effective_at"], 3, "policy.activate", payload, f"35:{entity['id']}")
            return
        if entity["policy_type"] == "relief" and not any(
            e["kind"] == "resident" and not e.get("removed") and e.get("health", 0) > 0
            for e in tx.state.entities.values()
        ):
            entity["failure_reason"] = "no_remaining_recipients"
            deactivate(tx, entity, "repealed")
            return
        pay(tx, entity["cost_cents"], "policy.activation", entity["id"], entity["id"])
        release(tx, entity["id"], "policy.fully_paid")
        old_id = tx.state.data.setdefault("active_policy_by_type", {}).get(entity["policy_type"])
        if old_id:
            deactivate(tx, tx.state.entities[old_id], "repealed")
        entity.update(
            status="active",
            activated_at=tx.state.sim_time,
            expires_at=tx.state.sim_time + settings.policy_duration_seconds,
        )
        kind, amount = entity["policy_type"], entity["amount_cents"]
        book = treasury(tx.state)
        if kind == "tax":
            book["tax_per_resident_cents"] = amount
        elif kind == "service":
            book["operating_budget_cents"] = amount
            book["prepaid_operating_cents"] += amount
        elif kind == "maintenance":
            gained = amount / settings.maintenance_cents_per_point
            tx.state.data["resilience_points"] = min(
                50, tx.state.data.get("resilience_points", 0) + gained
            )
            tx.emit(
                "infrastructure.resilience_funded", {"policy_id": entity["id"], "points": gained}
            )
        elif kind == "relief":
            residents = [
                tx.state.entities[r]
                for r in tx.state.data.get("resident_ids", [])
                if not tx.state.entities[r].get("removed")
                and tx.state.entities[r].get("health", 0) > 0
            ]
            if residents:
                share, remainder = divmod(amount, len(residents))
                for index, actor in enumerate(residents):
                    value = share + (index < remainder)
                    actor["cash_cents"] += value
                    actor["experience"]["policy"] = min(
                        20, value / max(1, actor["income_cents"]) * 20
                    )
                    tx.emit(
                        "resident.relief_received",
                        {
                            "resident_id": actor["id"],
                            "amount_cents": value,
                            "policy_id": entity["id"],
                        },
                        entity_refs=[actor["id"], entity["id"]],
                    )
        tx.state.data["active_policy_by_type"][kind] = entity["id"]
        tx.schedule(
            tx.state.sim_time + settings.evaluation_seconds,
            3,
            "policy.evaluate",
            payload,
            f"36:{entity['id']}",
        )
        tx.schedule(entity["expires_at"], 3, "policy.expire", payload, f"35:{entity['id']}")
        tx.emit(
            "policy.active",
            dict(entity),
            entity_refs=[entity["id"], *entity["complaint_ids"]],
            correlation_id=entity["decision_id"],
        )
        announce(tx, entity, "active")

    def evaluate(tx, payload):
        entity = tx.state.entities[payload["policy_id"]]
        if entity["evaluation"] is not None:
            return
        change = _average_satisfaction(tx.state) - entity["baseline_satisfaction"]
        book = treasury(tx.state)
        sustainable = (
            book["last_receipts_cents"] >= book["last_costs_cents"]
            and book["last_costs_cents"] > 0
            and book["shortfall_cents"] == 0
        )
        improved_finance = sustainable and book["shortfall_cents"] < entity["baseline_shortfall"]
        result = (
            "harmful"
            if change < -2
            else "beneficial"
            if change > 2 or improved_finance
            else "ineffective"
        )
        entity["evaluation"] = {
            "at": tx.state.sim_time,
            "satisfaction_delta": change,
            "sustainable_balance": sustainable,
            "result": result,
        }
        if result in {"beneficial", "harmful"}:
            change_authority(
                tx, 3 if result == "beneficial" else -3, "measured_policy_" + result, [entity["id"]]
            )
        for complaint_id in entity["complaint_ids"]:
            complaint = tx.state.entities[complaint_id]
            complaint["resolution"] = "resolved" if result == "beneficial" else "unresolved"
            complaint["policy_id"] = entity["id"]
        tx.emit(
            "policy.evaluated",
            {"policy_id": entity["id"], **entity["evaluation"]},
            entity_refs=[entity["id"], *entity["complaint_ids"]],
            correlation_id=entity["decision_id"],
        )
        announce(tx, entity, "evaluated")

    def communicate(tx, proposal, parameters):
        if not parameters.message.strip() or len(parameters.message) > 2000:
            raise ActionRejected(
                "invalid_message", "public communication requires 1–2000 characters"
            )
        mayor = tx.state.entities[proposal.actor_id]
        recipients = [
            r
            for r in tx.state.data.get("resident_ids", [])
            if parameters.audience == "city" or tx.state.entities[r]["node_id"] == mayor["node_id"]
        ]
        if recipients:
            create_report(
                tx,
                proposal.actor_id,
                recipients,
                "mayor_communication",
                {"message": parameters.message, "claim_status": "attributed_statement"},
                delay=settings.communication_delay_seconds,
            )
        tx.emit(
            "government.communication_submitted",
            {"audience": parameters.audience, "recipient_count": len(recipients)},
            source=proposal.actor_id,
            correlation_id=proposal.decision_id,
        )

    def request_report(tx, proposal, parameters):
        if parameters.target_id is not None and parameters.target_id not in proposal.targets:
            raise ActionRejected("undeclared_target", "report target must be declared and known")
        if parameters.department == "fiscal":
            fiscal_report(tx, finance, "mayor_requested_fiscal_records")
        elif parameters.department == "service":
            create_report(
                tx,
                "civil_departments",
                [proposal.actor_id],
                "service_status",
                {
                    "funded_capacity": tx.state.data.get("service_level", 1),
                    "deferred_maintenance": tx.state.data.get("deferred_maintenance", False),
                },
                confidence="confirmed",
                delay=settings.communication_delay_seconds,
            )
        else:
            if parameters.department == "dispatch":
                dispatch_id = tx.state.data.get("dispatch_id")
                records = query_records(tx.state, dispatch_id) if dispatch_id else []
            else:
                # A query exposes available camera records, not current incidents.
                records = [
                    record
                    for record in query_records(tx.state, proposal.actor_id)
                    if tx.state.entities.get(record["source"], {}).get("kind") == "camera"
                    and (parameters.target_id is None or record["source"] == parameters.target_id)
                ]
            records = records[-32:]
            references = sorted({ref for item in records for ref in item["known_ids"]})
            create_report(
                tx,
                parameters.department,
                [proposal.actor_id],
                "requested_records",
                {"department": parameters.department, "records": records[-32:]},
                known_ids=references,
                confidence="reported",
                delay=settings.communication_delay_seconds,
            )

    engine.registry.register("mayor.policy", {"mayor"}, PolicyParameters, policy)
    engine.registry.register("mayor.amend_policy", {"mayor"}, AmendPolicyParameters, amend)
    engine.registry.register("mayor.repeal_policy", {"mayor"}, RepealPolicyParameters, repeal)
    engine.registry.register("mayor.communicate", {"mayor"}, CommunicateParameters, communicate)
    engine.registry.register(
        "mayor.request_report", {"mayor"}, ReportRequestParameters, request_report
    )
    engine.register("policy.activate", activate)
    engine.register("policy.evaluate", evaluate)
    engine.register(
        "policy.expire",
        lambda tx, p: (
            deactivate(tx, tx.state.entities[p["policy_id"]], "expired")
            if tx.state.entities[p["policy_id"]]["status"] == "active"
            else None
        ),
    )
