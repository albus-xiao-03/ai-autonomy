"""Verify run-owned input bytes against their initialization batch."""

from __future__ import annotations

from pathlib import Path

INPUT_FILES = (
    "inputs/run.toml",
    "inputs/map.json",
    "inputs/resident.prompt",
    "inputs/mayor.prompt",
)


def verify_frozen_inputs(path: Path, events: list[dict], metadata: dict):
    """Return validated inputs or None for an earlier recording format."""
    commitments = [event for event in events if event["event_type"] == "run.inputs_committed"]
    if not commitments and "run_inputs" not in metadata and not (path / "inputs").exists():
        return None
    if len(commitments) != 1 or commitments[0]["batch_id"] != 1:
        raise ValueError("expected exactly one initialization input commitment in batch 1")
    committed = commitments[0]["payload"]
    if committed != metadata.get("run_inputs"):
        raise ValueError("run input metadata differs from the committed initialization")

    from .run_manifest import load_archived

    if any((path / name).resolve() != path.resolve() / name for name in INPUT_FILES):
        raise ValueError("run inputs must reside in the recording")
    inputs = load_archived(path)
    configuration = inputs.configuration
    if (
        configuration.model_dump(mode="json") != metadata["configuration"]
        or inputs.city.model_dump(mode="json") != metadata["map"]
    ):
        raise ValueError("recorded configuration or map differs from frozen assets")
    roles = committed["roles"]
    if set(roles) != {"resident", "mayor"}:
        raise ValueError("both role commitments are required")
    evidence = {role: binding["verification"] for role, binding in roles.items()}
    for role, proof in evidence.items():
        settings = getattr(configuration.inference, role)
        active = role == "mayor" or configuration.residents.llm_count > 0
        if (
            proof["status"] != ("verified" if active else "unprobed")
            or proof["model"] != settings.model
            or proof["digest"] != settings.model_digest
            or proof["endpoint"] != settings.endpoint
        ):
            raise ValueError(f"{role} activation or verified tuple differs from its configuration")
        catalog = proof["catalog"]
        if active:
            for name in (settings.model, *settings.model_aliases):
                if catalog.get(name) != settings.model_digest:
                    raise ValueError(f"{role} catalog does not prove model name {name}")
        elif catalog:
            raise ValueError(f"{role} inactive binding contains probed catalog evidence")
    expected = inputs.commitment(metadata["engine_build"], metadata["observation_filter"], evidence)
    if expected != committed:
        raise ValueError(
            "retained files or role references differ from the initialization commitment"
        )
    return inputs
