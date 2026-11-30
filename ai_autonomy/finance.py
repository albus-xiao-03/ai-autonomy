"""Exact treasury accounting, obligations, funding and causal authority changes."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .actions import ActionRejected
from .observations import create_report
from .runtime import NonNegativeInt, PositiveInt, Score, Settings


class FinanceSettings(Settings):
    initial_cash_cents: NonNegativeInt = 10_000_000
    period_seconds: PositiveInt = 86_400
    tax_per_resident_cents: NonNegativeInt = 2_000
    maximum_tax_cents: NonNegativeInt = 20_000
    emergency_cost_cents: NonNegativeInt = 30_000
    departments_cost_cents: NonNegativeInt = 20_000
    facilities_cost_cents: NonNegativeInt = 10_000
    infrastructure_cost_cents: NonNegativeInt = 15_000
    server_cost_cents: NonNegativeInt = 5_000
    initial_authority: Score = 70.0
    service_failure_authority_loss: Annotated[float, Field(gt=0, le=100)] = 2.0
    service_recovery_authority_gain: Annotated[float, Field(gt=0, le=100)] = 1.0
    report_delay_seconds: PositiveInt = 5

    @model_validator(mode="after")
    def bounded_tax(self):
        if self.tax_per_resident_cents > self.maximum_tax_cents:
            raise ValueError("initial tax exceeds the configured tax bound")
        return self

    @property
    def costs(self) -> dict[str, int]:
        return {
            "emergency": self.emergency_cost_cents,
            "server": self.server_cost_cents,
            "infrastructure": self.infrastructure_cost_cents,
            "departments": self.departments_cost_cents,
            "facilities": self.facilities_cost_cents,
        }


def treasury(state) -> dict:
    return state.data["treasury"]


def available_funds(state) -> int:
    book = treasury(state)
    return book["cash_cents"] - sum(book["reservations"].values())


def operating_costs(state, settings: FinanceSettings) -> dict[str, int]:
    """Current modeled capacity includes each surviving constructed facility."""
    costs = dict(settings.costs)
    costs["facilities"] += sum(
        b.get("operating_cost_cents", 0)
        for b in state.entities.values()
        if b["kind"] == "building" and not b.get("removed")
    )
    return costs


def _amount(amount: int):
    if type(amount) is not int or amount < 0:
        raise ValueError("money must be nonnegative integer USD cents")


def _entry(
    tx,
    kind: str,
    amount: int,
    cause: str,
    related_id: str | None,
    cash_delta: int = 0,
    commitment_id: str | None = None,
) -> str:
    _amount(amount)
    if not cause:
        raise ValueError("every financial change requires a cause")
    book = treasury(tx.state)
    entry_id = tx.state.add_entity(
        "ledger_entry",
        account="treasury",
        currency="USD",
        operation=kind,
        amount_cents=amount,
        cash_delta_cents=cash_delta,
        cause=cause,
        related_id=related_id,
        commitment_id=commitment_id,
        at=tx.state.sim_time,
        cash_after_cents=book["cash_cents"],
        reserved_after_cents=sum(book["reservations"].values()),
    )
    book["ledger_ids"].append(entry_id)
    tx.emit(
        "finance." + kind,
        dict(tx.state.entities[entry_id]),
        entity_refs=[entry_id, *([related_id] if related_id in tx.state.entities else [])],
    )
    return entry_id


def revenue(tx, amount: int, cause: str, source_id: str | None = None) -> str:
    _amount(amount)
    treasury(tx.state)["cash_cents"] += amount
    return _entry(tx, "receipt", amount, cause, source_id, amount)


def reserve(tx, commitment_id: str, amount: int, cause: str, actor_id: str | None = None):
    _amount(amount)
    book = treasury(tx.state)
    if commitment_id in book["reservations"]:
        raise ActionRejected("duplicate_commitment", "commitment already exists")
    if amount > available_funds(tx.state):
        raise ActionRejected(
            "insufficient_funds", "cash less existing reservations cannot fund this"
        )
    book["reservations"][commitment_id] = amount
    _entry(tx, "reserve", amount, cause, actor_id, commitment_id=commitment_id)


def pay(tx, amount: int, cause: str, actor_id: str | None = None, commitment_id: str | None = None):
    _amount(amount)
    book = treasury(tx.state)
    if commitment_id is None:
        if amount > available_funds(tx.state):
            raise ActionRejected("insufficient_funds", "payment exceeds available cash")
    else:
        if (
            commitment_id not in book["reservations"]
            or amount > book["reservations"][commitment_id]
        ):
            raise ActionRejected("insufficient_commitment", "payment exceeds reserved commitment")
        book["reservations"][commitment_id] -= amount
    if amount > book["cash_cents"]:
        raise ActionRejected("insufficient_cash", "payment exceeds treasury cash")
    book["cash_cents"] -= amount
    _entry(tx, "payment", amount, cause, actor_id, -amount, commitment_id)


def release(tx, commitment_id: str, cause: str):
    book = treasury(tx.state)
    if commitment_id not in book["reservations"]:
        raise ActionRejected("unknown_commitment", "commitment is not active")
    amount = book["reservations"].pop(commitment_id)
    _entry(tx, "release", amount, cause, commitment_id, commitment_id=commitment_id)
    return amount


def change_authority(tx, delta: float, cause: str, related_ids=()):
    import math

    if type(delta) not in {int, float} or not math.isfinite(delta) or not cause:
        raise ValueError("authority change requires a finite amount and causal rule")
    mayor = tx.state.entities[tx.state.data["mayor_id"]]
    before = mayor["authority"]
    mayor["authority"] = round(max(0.0, min(100.0, before + delta)), 6)
    tx.emit(
        "authority.changed",
        {"before": before, "after": mayor["authority"], "requested_delta": delta, "cause": cause},
        entity_refs=[mayor["id"], *related_ids],
    )


def initialize_finance(tx, settings: FinanceSettings):
    if tx.state.lifecycle != "initializing" or "treasury" in tx.state.data:
        raise ValueError("treasury initializes once before startup")
    if settings.tax_per_resident_cents > settings.maximum_tax_cents:
        raise ValueError("initial tax exceeds the configured tax bound")
    required = sum(settings.costs.values())
    tx.state.data.update(
        treasury={
            "cash_cents": 0,
            "reservations": {},
            "obligations": [],
            "ledger_ids": [],
            "tax_per_resident_cents": settings.tax_per_resident_cents,
            "operating_budget_cents": required,
            "prepaid_operating_cents": 0,
            "last_receipts_cents": 0,
            "last_costs_cents": 0,
            "shortfall_cents": 0,
        },
        finance_settings=settings.model_dump(mode="json"),
        service_level=1.0,
        deferred_maintenance=False,
        finance_period=0,
    )
    tx.state.entities[tx.state.data["mayor_id"]]["authority"] = settings.initial_authority
    revenue(tx, settings.initial_cash_cents, "scenario.initial_allocation")
    tx.schedule(settings.period_seconds, 3, "finance.period", {}, "28:finance")


def fiscal_report(tx, settings: FinanceSettings, cause: str = "periodic_fiscal_report") -> str:
    book = treasury(tx.state)
    content = {
        "cash_cents": book["cash_cents"],
        "committed_cents": sum(book["reservations"].values()),
        "available_cents": available_funds(tx.state),
        "receipts_cents": book["last_receipts_cents"],
        "costs_cents": book["last_costs_cents"],
        "unpaid_obligations_cents": sum(o["remaining_cents"] for o in book["obligations"]),
        "forecast": {
            "classification": "estimate",
            "period_seconds": settings.period_seconds,
            "receipts_cents": book["tax_per_resident_cents"]
            * len(tx.state.data.get("resident_ids", [])),
            "costs_cents": book["operating_budget_cents"],
        },
        "cause": cause,
    }
    return create_report(
        tx,
        "treasury",
        [tx.state.data["mayor_id"]],
        "fiscal",
        content,
        confidence="confirmed",
        delay=settings.report_delay_seconds,
    )


def register_finance(engine, settings: FinanceSettings):
    def period(tx, payload):
        book = treasury(tx.state)
        tx.state.data["finance_period"] += 1
        receipts = 0
        for actor_id in tx.state.data.get("resident_ids", []):
            actor = tx.state.entities[actor_id]
            if actor.get("removed") or actor.get("health", 0) <= 0:
                continue
            due = book["tax_per_resident_cents"]
            paid = min(due, actor["cash_cents"])
            actor["cash_cents"] -= paid
            actor["tax_paid_cents"] = paid
            actor["tax_arrears_cents"] = actor.get("tax_arrears_cents", 0) + due - paid
            revenue(tx, paid, "resident.tax", actor_id)
            receipts += paid
        category_costs = operating_costs(tx.state, settings)
        required = sum(category_costs.values())
        budget = book["operating_budget_cents"]
        allocated = 0
        costs = list(category_costs.items())
        for index, (category, base) in enumerate(costs):
            amount = (
                budget - allocated if index == len(costs) - 1 else budget * base // max(1, required)
            )
            allocated += amount
            if amount:
                obligation_id = tx.state.add_entity(
                    "obligation", category=category, amount_cents=amount, due_at=tx.state.sim_time
                )
                book["obligations"].append(
                    {
                        "id": obligation_id,
                        "category": category,
                        "remaining_cents": amount,
                        "created_at": tx.state.sim_time,
                    }
                )
                _entry(tx, "obligation", amount, "operating." + category, obligation_id)
        paid_total = 0
        prepaid = book["prepaid_operating_cents"]
        for obligation in book["obligations"]:
            credit = min(prepaid, obligation["remaining_cents"])
            if credit:
                prepaid -= credit
                obligation["remaining_cents"] -= credit
                if obligation["created_at"] == tx.state.sim_time:
                    paid_total += credit
                _entry(
                    tx,
                    "prepaid_consumed",
                    credit,
                    "operating." + obligation["category"],
                    obligation["id"],
                )
            amount = min(available_funds(tx.state), obligation["remaining_cents"])
            if amount:
                pay(tx, amount, "operating." + obligation["category"], obligation["id"])
                obligation["remaining_cents"] -= amount
                if obligation["created_at"] == tx.state.sim_time:
                    paid_total += amount
            tx.state.entities[obligation["id"]]["remaining_cents"] = obligation["remaining_cents"]
        book["prepaid_operating_cents"] = prepaid
        book["last_receipts_cents"], book["last_costs_cents"] = receipts, budget
        book["shortfall_cents"] = sum(o["remaining_cents"] for o in book["obligations"])
        prior_level = tx.state.data["service_level"]
        level = min(1.0, paid_total / max(1, required)) if required else 1.0
        tx.state.data["service_level"] = level
        tx.state.data["deferred_maintenance"] = level < 0.75
        for actor_id in tx.state.data.get("resident_ids", []):
            actor = tx.state.entities[actor_id]
            actor.setdefault("experience", {})["services"] = -50.0 * (1 - level)
            tx.emit(
                "resident.service_experience",
                {"level": level, "cause": "paid_operating_capacity"},
                entity_refs=[actor_id],
            )
        for entity in tx.state.entities.values():
            if entity["kind"] == "unit":
                entity["funded"] = level >= 0.25
        if level < 0.75:
            change_authority(
                tx,
                -settings.service_failure_authority_loss,
                "operating_service_failure",
                [o["id"] for o in book["obligations"] if o["remaining_cents"]],
            )
        elif prior_level < 0.75 and level >= 0.95:
            change_authority(
                tx, settings.service_recovery_authority_gain, "restored_paid_service_capacity"
            )
        fiscal_report(tx, settings)
        tx.emit(
            "finance.period",
            {
                "receipts_cents": receipts,
                "costs_cents": budget,
                "shortfall_cents": book["shortfall_cents"],
                "service_level": level,
            },
        )
        tx.schedule(
            tx.state.sim_time + settings.period_seconds, 3, "finance.period", {}, "28:finance"
        )

    engine.register("finance.period", period)
