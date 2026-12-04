"""Resolve one complete run from original bytes, live or from its audit directory."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import MappingProxyType

from .audit import canonical, digest
from .geography import CityMap, parse_map
from .hazards import validate_hazard_area
from .scenario import RunConfig

ROLES = ("resident", "mayor")
INPUT_FILES = {"toml": "run.toml", "map": "map.json", **{r: f"{r}.prompt" for r in ROLES}}


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _check_toml_values(value, location):
    """Identify TOML values the finite-JSON run format cannot represent."""
    if isinstance(value, dict):
        for name, item in value.items():
            _check_toml_values(item, f"{location}.{name}" if location else name)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_toml_values(item, f"{location}[{index}]")
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{location}: expected a finite number")
    elif not isinstance(value, (str, int)):
        raise TypeError(f"{location}: TOML {type(value).__name__} is not a JSON value")


def _keys(value, expected, location):
    if not isinstance(value, dict):
        raise TypeError(f"{location}: expected a table")
    for key in sorted(expected - value.keys()):
        raise ValueError(f"{location}.{key}: required field missing")
    for key in sorted(value.keys() - expected):
        raise ValueError(f"{location}.{key}: unknown field")


def _reference(value, field):
    if not isinstance(value, str) or not value.strip() or Path(value).is_absolute():
        raise ValueError(f"{field}: expected a nonempty relative asset path")
    return value


@cache
def _scenario_schema():
    return RunConfig.model_json_schema()


def _explicit(value, schema, definitions, location):
    """Walk declared objects, lists and named pools before any defaults can apply."""
    if "$ref" in schema:
        schema = definitions[schema["$ref"].split("/")[-1]]
    if "properties" in schema:
        _keys(value, schema["properties"].keys(), location)
        for key, field in schema["properties"].items():
            _explicit(value[key], field, definitions, f"{location}.{key}")
    elif isinstance(value, dict) and isinstance(schema.get("additionalProperties"), dict):
        for key, entry in value.items():
            _explicit(entry, schema["additionalProperties"], definitions, f"{location}.{key}")
    elif isinstance(value, list) and "items" in schema:
        for i, entry in enumerate(value):
            _explicit(entry, schema["items"], definitions, f"{location}[{i}]")


def _selection(value):
    mode = value.get("mode") if isinstance(value, dict) else None
    fields = {
        "none": {"mode"},
        "file": {"mode", "file", "sha256"},
        "native": {"mode", "identity"},
    }
    if not isinstance(mode, str) or mode not in fields:
        raise ValueError("filter.mode: expected none, file or native")
    _keys(value, fields[mode], "filter")
    if mode == "file":
        _reference(value["file"], "filter.file")
        if Path(value["file"]).suffix != ".py":
            raise ValueError("filter.file: expected a local .py entry file")
        if not re.fullmatch(r"[a-f0-9]{64}", str(value["sha256"])):
            raise ValueError("filter.sha256: expected a full lowercase SHA-256")
    elif mode == "native":
        identity = value["identity"]
        _keys(identity, {"entry", "qualname", "kind", "sha256", "provenance"}, "filter.identity")
        if not (
            identity["kind"] in ("class", "function")
            and all(isinstance(identity[k], str) and identity[k] for k in ("entry", "qualname"))
            and (
                identity["provenance"] == "source_file"
                and re.fullmatch(r"[a-f0-9]{64}", str(identity["sha256"]))
                or identity["provenance"] == "unavailable"
                and identity["sha256"] == "unavailable"
            )
        ):
            raise ValueError("filter.identity: expected the native binding identity")
    return value


@dataclass(frozen=True)
class RunInputs:
    path: Path
    configuration: RunConfig
    city: CityMap
    raw: Mapping[str, bytes]
    references: Mapping[str, str]
    hashes: Mapping[str, str]
    frame: str
    filter_json: str
    revision_sha256: str
    configuration_sha256: str

    @property
    def prompts(self):
        return {role: self.raw[role].decode("utf-8") for role in ROLES}

    @property
    def prompt_references(self):
        return {role: self.references[role] for role in ROLES}

    @property
    def filter(self):
        return json.loads(self.filter_json)

    def open_file_binding(self):
        from .hook_binding import FileBinding
        from .venv_lease import acquire_reader

        entry = (self.path.parent / self.filter["file"]).resolve(strict=True)
        return FileBinding(entry, acquire_reader())

    def check_binding(self, identity, *, compare_path=True):
        choice = self.filter
        if choice["mode"] == "file":
            ok = (
                identity
                and identity.get("provenance") == "entry_bytes"
                and (
                    not compare_path
                    or identity.get("entry") == str((self.path.parent / choice["file"]).resolve())
                )
                and identity.get("sha256") == choice["sha256"]
            )
        elif choice["mode"] == "native":
            declared = choice["identity"]
            if declared["provenance"] == "unavailable":
                declared["sha256"] = None
            ok = identity == declared
        else:
            ok = identity is None
        if not ok:
            raise ValueError(f"{self.path}: filter selection differs from process binding")

    def commitment(self, engine_build, observation_filter, verification):
        self.check_binding(observation_filter, compare_path=False)
        config = self.configuration
        return {
            "schema_version": "1.0.0",
            "toml_sha256": self.hashes["toml"],
            "revision_sha256": self.revision_sha256,
            "configuration_sha256": self.configuration_sha256,
            "map": {
                "reference": self.references["map"],
                "sha256": self.hashes["map"],
                "map_id": self.city.map_id,
                "map_version": self.city.map_version,
                "frame": self.frame,
            },
            "roles": {
                role: {
                    "reference": self.references[role],
                    "sha256": self.hashes[role],
                    "endpoint": getattr(config.inference, role).endpoint,
                    "model": getattr(config.inference, role).model,
                    "model_digest": getattr(config.inference, role).model_digest,
                    "verification": verification[role],
                }
                for role in ROLES
            },
            "engine_build": engine_build,
            "observation_filter": observation_filter,
        }

    def archive(self, directory):
        """Publish and fsync all bytes before the first initialization batch."""
        directory = Path(directory)
        folder = directory / "inputs"
        folder.mkdir()
        for key, name in INPUT_FILES.items():
            with (folder / name).open("xb") as stream:
                stream.write(self.raw[key])
                stream.flush()
                os.fsync(stream.fileno())
        for parent in (folder, directory):
            fd = os.open(parent, os.O_DIRECTORY | os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)


def _resolve(path, toml_bytes, read_asset, *, archived=False, allowed_filter=None):
    raw = {"toml": toml_bytes}
    hashes = {"toml": _sha(toml_bytes)}
    document = tomllib.loads(toml_bytes.decode("utf-8"))
    _check_toml_values(document, "")
    _keys(document, {"format_version", "scenario", "map", "prompts", "filter"}, "manifest")
    if document["format_version"] != "1.0.0":
        raise ValueError("format_version: expected 1.0.0")
    _keys(document["map"], {"file", "sha256", "frame"}, "map")
    _keys(document["prompts"], set(ROLES), "prompts")
    selection = _selection(document["filter"])
    if allowed_filter is not None and selection != allowed_filter:
        raise ValueError("filter: browser revisions must preserve the process-selected filter")

    data = document["scenario"]
    if not isinstance(data, dict):
        raise TypeError("scenario: expected a table")
    if "map_data" in data:
        raise ValueError("scenario.map_data: select the map asset using map.file")
    data["map_data"] = None
    schema = _scenario_schema()
    _explicit(data, schema, schema["$defs"], "scenario")
    seed = data["seed"]
    if type(seed) is not str or not re.fullmatch(r"0|[1-9][0-9]{0,19}", seed) or int(seed) >= 2**64:
        raise ValueError("scenario.seed: expected quoted unsigned 64-bit decimal")
    data["seed"] = int(seed)
    for role in ROLES:
        if data["inference"][role]["threads"] == "auto":
            data["inference"][role]["threads"] = None
    config = RunConfig.model_validate_json(canonical(data))
    refs = {"map": _reference(document["map"]["file"], "map.file")}
    refs.update({r: _reference(document["prompts"][r], f"prompts.{r}") for r in ROLES})
    for key, ref in refs.items():
        try:
            raw[key] = read_asset(key, ref)
            hashes[key] = _sha(raw[key])
        except (OSError, ValueError) as exc:
            raise ValueError(f"{key} asset {ref}: {exc}") from exc
    if refs["resident"] == refs["mayor"] and raw["resident"] != raw["mayor"]:
        raise ValueError("shared prompt reference has conflicting role bytes")
    if hashes["map"] != document["map"]["sha256"]:
        raise ValueError(f"map.sha256: {refs['map']} digest differs from declared map")
    try:
        city = parse_map(raw["map"])
    except ValueError as exc:
        raise ValueError(f"map.file ({refs['map']}): {exc}") from exc
    frame = document["map"]["frame"]
    if frame != map_frame(city):
        raise ValueError("map.frame: coordinate identity differs from map")
    if (city.map_id, city.map_version) != (config.map_id, config.map_version):
        raise ValueError("scenario.map_id/map_version differs from map.file")
    homes = {site.id for site in city.buildings if site.kind == "residential"}
    if not homes or set(config.residents.home_ids) - homes:
        raise ValueError("scenario.residents.home_ids: expected residential sites on this map")
    for i, event in enumerate(config.scheduled_hazards):
        try:
            validate_hazard_area(event, city)
        except ValueError as exc:
            raise ValueError(f"scenario.scheduled_hazards[{i}]: {exc}") from exc
    for role in ROLES:
        try:
            prompt = raw[role].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"prompts.{role}: {refs[role]} is not UTF-8") from exc
        if not prompt.strip():
            raise ValueError(f"prompts.{role}: {refs[role]} is blank")
    if (
        selection["mode"] == "file"
        and not archived
        and _sha(read_asset("filter", selection["file"])) != selection["sha256"]
    ):
        raise ValueError(f"filter.sha256: {selection['file']} digest mismatch")

    config_hash = digest(config.model_dump(mode="json"))
    revision = digest(
        {
            "format_version": document["format_version"],
            "references": refs,
            "sha256": hashes,
            "configuration_sha256": config_hash,
        }
    )
    return RunInputs(
        path,
        config,
        city,
        MappingProxyType(raw),
        MappingProxyType(refs),
        MappingProxyType(hashes),
        frame,
        canonical(selection),
        revision,
        config_hash,
    )


def map_frame(city):
    return "local-east-north-meters" if city.schema_version == "1.0.0" else city.frame


def load_manifest(path, *, toml_bytes=None, workspace=None, allowed_assets=(), allowed_filter=None):
    """Freeze a caller-selected file. Browser references are confined to its workspace."""
    if not isinstance(path, (str, Path)) or not str(path).strip():
        raise ValueError("manifest: supply a path to a complete run TOML")
    path = Path(path).resolve()

    captured = {}

    def read_asset(key, reference):
        target = (path.parent / reference).resolve()
        if workspace and not target.is_relative_to(workspace) and target not in allowed_assets:
            raise ValueError(f"{key}: reference outside the selected workspace")
        if not target.is_file():
            raise ValueError(f"{key}: expected a regular file at {target}")
        if target not in captured:
            captured[target] = target.read_bytes()
        return captured[target]

    try:
        return _resolve(
            path,
            path.read_bytes() if toml_bytes is None else toml_bytes,
            read_asset,
            allowed_filter=allowed_filter,
        )
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def load_archived(directory):
    """Read fixed run-owned filenames. Never follow a reference in a retained TOML."""
    folder = Path(directory) / "inputs"

    def read(key, _ref):
        target = folder / INPUT_FILES[key]
        if folder.is_symlink() or target.is_symlink() or not target.is_file():
            raise ValueError(f"missing or indirect archived input {target}")
        return target.read_bytes()

    return _resolve(folder / INPUT_FILES["toml"], read("toml", ""), read, archived=True)
