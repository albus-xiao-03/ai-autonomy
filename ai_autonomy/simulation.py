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


def create_simulation(
    configuration=None,
    *,
    city=None,
    audit_directory=None,
    run_id=None,
    observation_filter=None,
    _replay_outcomes=None,
):
    """Compose the complete headless city; HTTP and renderer are optional clients.

    The returned inference service is initialized for identical live/replay
    provenance. Only its live runner opens transport; replay calls ingest.
    """
    from .civic import register_civic
    from .dispatch import initialize_dispatch, register_dispatch
    from .finance import fiscal_report, initialize_finance, register_finance
    from .government import register_government
    from .hazards import initialize_hazards, register_hazards, schedule_hazard, validate_hazard_area
    from .hook_binding import bind
    from .hook_evidence import CONTRACT
    from .inference import InferenceService
    from .infrastructure import initialize_infrastructure, register_infrastructure
    from .projects import register_projects
    from .residents import initialize_residents, register_residents
    from .scenario import RunConfig

    configuration = configuration or RunConfig()
    configuration = RunConfig.model_validate_json(configuration.model_dump_json())
    city = city or configuration.map_data or load_map()
    city = CityMap.model_validate_json(city.model_dump_json())
    if (configuration.map_id, configuration.map_version) != (city.map_id, city.map_version):
        raise ValueError("configuration and map identities/versions do not match")
    for command in configuration.scheduled_hazards:
        validate_hazard_area(command, city)
    run_id = run_id or uuid.uuid4().hex
    binding = bind(observation_filter) if observation_filter is not None else None
    binding_id = (
        _replay_outcomes.binding
        if _replay_outcomes is not None
        else binding.identity
        if binding is not None
        else None
    )
    metadata = {
        "engine_build": source_build(),
        "python_version": platform.python_version(),
        "configuration": configuration.model_dump(mode="json"),
        "map": city.model_dump(mode="json"),
        "hook_contract": CONTRACT,
        "observation_filter": binding_id,
        "synthetic": True,
    }
    audit = (
        AuditWriter(run_id, audit_directory, metadata)
        if audit_directory is not None
        else MemoryAudit(run_id, metadata)
    )
    engine = Engine(
        seed=configuration.seed, horizon=configuration.horizon_seconds, run_id=run_id, audit=audit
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
    register_residents(engine, city, configuration.residents)
    register_dispatch(engine, city, configuration.services)
    register_finance(engine, configuration.finance)
    register_government(engine, configuration.government, configuration.finance)
    register_projects(engine, configuration.projects)
    register_infrastructure(engine, city, configuration.infrastructure)
    register_hazards(engine, city, configuration.hazards)
    register_civic(engine, configuration.civic)

    def initialize(tx):
        populate_city(tx, city)
        initialize_residents(tx, city, configuration.residents)
        initialize_dispatch(tx, city, configuration.services)
        initialize_finance(tx, configuration.finance)
        initialize_infrastructure(tx, city, configuration.infrastructure)
        engine.infrastructure_refresh(tx)
        initialize_hazards(tx, configuration.hazards)
        for command in configuration.scheduled_hazards:
            schedule_hazard(tx, command)
        fiscal_report(tx, configuration.finance, "initial_fiscal_records")
        tx.state.data["civic_settings"] = configuration.civic.model_dump(mode="json")

    engine.initialize(initialize)
    service = InferenceService(
        engine,
        configuration.inference,
        city=city,
        binding=binding,
        replay_outcomes=_replay_outcomes,
    )
    try:
        service.initialize()
        engine.start()
    except BaseException:
        try:
            service.release_hooks()
        finally:
            audit.close()
        raise
    engine.inference_service = service
    engine.city = city
    engine.configuration = configuration
    return engine


async def close_run(engine):
    """Drain transports and actor bindings, then close the audit even on error."""
    import sys
    from contextlib import closing

    primary = sys.exception()
    try:
        with closing(engine.audit):
            await engine.inference_service.close()
    except Exception as exc:
        if primary is None:
            raise
        # A secondary cleanup error must not replace an attributable hook failure
        # or turn operator cancellation into another kind of failure.
        primary.add_note(f"run cleanup also failed ({type(exc).__name__})")
