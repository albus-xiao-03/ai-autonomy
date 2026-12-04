"""Headless composition of the milestone-tested city components."""

from __future__ import annotations

import hashlib
import platform
import uuid
from pathlib import Path

from .actions import register_no_action
from .audit import AuditWriter, MemoryAudit
from .city import populate_city
from .engine import Engine
from .observations import register_observations


def source_build() -> str:
    """Identify exact Python implementation, including uncommitted development."""
    source = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        source.update(path.name.encode())
        source.update(path.read_bytes())
    return source.hexdigest()


async def create_simulation(
    manifest=None, *, audit_directory=None, run_id=None, observation_filter=None, expected_hash=None
):
    """Start a durable live run from the exact file revision verified before initialization."""
    from .run_manifest import load_manifest

    inputs = load_manifest(manifest)
    return await _start_inputs(
        inputs,
        audit_directory=audit_directory,
        run_id=run_id,
        observation_filter=observation_filter,
        expected_hash=expected_hash,
    )


async def create_resident_simulation(manifest=None, **options):
    """Compatibility name for the file-backed live factory."""
    return await create_simulation(manifest, **options)


async def _start_inputs(
    inputs, *, audit_directory=None, run_id=None, observation_filter=None, expected_hash=None
):
    from .hook_binding import bind
    from .inference import verify_models

    if expected_hash is not None and expected_hash != inputs.revision_sha256:
        raise ValueError(f"{inputs.path}: reviewed revision changed; reload the manifest")
    binding = bind(observation_filter)
    owns_binding = inputs.filter["mode"] == "file" and binding is None
    if owns_binding:
        binding = inputs.open_file_binding()
    try:
        inputs.check_binding(binding.identity if binding is not None else None)
        verification = await verify_models(
            inputs.configuration.inference,
            resident_active=inputs.configuration.residents.llm_count > 0,
        )
        run_id = run_id or uuid.uuid4().hex
        engine = _compose_simulation(
            inputs,
            verification=verification,
            audit_directory=audit_directory
            if audit_directory is not None
            else Path("runs") / run_id,
            run_id=run_id,
            binding=binding,
        )
    except BaseException:
        if owns_binding:
            binding.close()
        raise
    engine.owned_filter = binding if owns_binding else None
    return engine


def _compose_simulation(
    inputs, *, verification, run_id, audit_directory=None, binding=None, _replay_outcomes=None
):
    """Compose frozen inputs using preflight evidence or the same recorded evidence on replay."""
    from .civic import register_civic
    from .dispatch import initialize_dispatch, register_dispatch
    from .finance import fiscal_report, initialize_finance, register_finance
    from .government import register_government
    from .hazards import initialize_hazards, register_hazards, schedule_hazard
    from .hook_evidence import CONTRACT
    from .inference import InferenceService
    from .infrastructure import initialize_infrastructure, register_infrastructure
    from .projects import register_projects
    from .residents import initialize_residents, register_residents

    configuration = inputs.configuration
    city = inputs.city
    binding_id = (
        _replay_outcomes.binding
        if _replay_outcomes is not None
        else binding.identity
        if binding is not None
        else None
    )
    build = source_build()
    commitment = inputs.commitment(build, binding_id, verification)
    metadata = {
        "engine_build": build,
        "run_inputs": commitment,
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
    service = None
    try:
        if audit_directory is not None:
            inputs.archive(audit.directory)
        engine = Engine(
            seed=configuration.seed,
            horizon=configuration.horizon_seconds,
            run_id=run_id,
            audit=audit,
        )
        register_no_action(engine.registry)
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
            tx.emit("run.inputs_committed", commitment)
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
            prompts=inputs.prompts,
            verification=verification,
        )
        service.initialize()
        engine.start()
    except BaseException:
        try:
            if service is not None:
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
    from contextlib import ExitStack

    primary = sys.exception()
    try:
        with ExitStack() as cleanup:
            if getattr(engine, "owned_filter", None) is not None:
                cleanup.callback(engine.owned_filter.close)
            cleanup.callback(engine.audit.close)
            await engine.inference_service.close()
    except Exception as exc:
        if primary is None:
            raise
        # A secondary cleanup error must not replace an attributable hook failure
        # or turn operator cancellation into another kind of failure.
        primary.add_note(f"run cleanup also failed ({type(exc).__name__})")
