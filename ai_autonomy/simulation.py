"""Headless composition of the milestone-tested city components."""

from __future__ import annotations

import hashlib
import platform
import uuid
from pathlib import Path

from .actions import NoActionParameters
from .audit import AuditWriter, MemoryAudit
from .city import populate_city
from .engine import Engine
from .geography import CityMap, load_map
from .observations import register_observations
from .runtime import ResidentScenario


def source_build() -> str:
    """Identify exact Python implementation, including uncommitted development."""
    source = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        source.update(path.name.encode())
        source.update(path.read_bytes())
    return source.hexdigest()


def create_resident_simulation(
    scenario: ResidentScenario | None = None,
    *,
    city: CityMap | None = None,
    audit_directory: str | Path | None = None,
    run_id: str | None = None,
) -> Engine:
    """M3 development scenario; live LLM integration is explicitly a later gate."""
    from .residents import initialize_residents, register_residents

    scenario = scenario or ResidentScenario()
    # Revalidate even caller-created instances; unchecked model_copy is not admission.
    scenario = ResidentScenario.model_validate_json(scenario.model_dump_json())
    city = city or load_map()
    if (scenario.map_id, scenario.map_version) != (city.map_id, city.map_version):
        raise ValueError("scenario and map identities/versions do not match")
    run_id = run_id or uuid.uuid4().hex
    metadata = {
        "engine_build": source_build(),
        "python_version": platform.python_version(),
        "configuration": scenario.model_dump(mode="json"),
        "map": city.model_dump(mode="json"),
        "synthetic": True,
        "integration_stage": "M3; LLM residents await live M7 integration",
    }
    audit = (
        AuditWriter(run_id, audit_directory, metadata)
        if audit_directory is not None
        else MemoryAudit(run_id, metadata)
    )
    engine = Engine(
        seed=scenario.seed, horizon=scenario.horizon_seconds, run_id=run_id, audit=audit
    )
    engine.registry.register(
        "no_action",
        {"resident", "mayor"},
        NoActionParameters,
        lambda tx, proposal, parameters: tx.emit(
            "decision.no_action",
            {"deliberate": True},
            source=proposal.actor_id,
            correlation_id=proposal.decision_id,
        ),
    )
    register_observations(engine, city)
    register_residents(engine, city, scenario.residents)

    def initialize(tx):
        populate_city(tx, city)
        initialize_residents(tx, city, scenario.residents)

    engine.initialize(initialize)
    engine.start()
    return engine
