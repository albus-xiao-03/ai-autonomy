"""File-owned operator setup and create-only TOML revisions."""

import json
import os
import tomllib
import uuid
from typing import Literal

from pydantic import Field

from .run_manifest import ROLES, load_manifest
from .runtime import Settings


class Reviewed(Settings):
    revision_id: str = Field(min_length=1)
    expected_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class ModelChoice(Settings):
    endpoint: str
    model: str
    model_digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class RevisionEdit(Reviewed):
    toml: str
    seed: str | None = None
    models: dict[Literal["mayor", "resident"], ModelChoice] = Field(default_factory=dict)


def _literal(value):
    if isinstance(value, list):
        return "[" + ", ".join(_literal(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{_key(k)} = {_literal(v)}" for k, v in value.items()) + " }"
    if isinstance(value, (str, bool, int, float)):
        return json.dumps(value, ensure_ascii=False, allow_nan=False).replace("\x7f", "\\u007f")
    raise ValueError("expected a manifest string, number, boolean, table or array")


def _key(name):
    return (
        name
        if name.isascii() and name.replace("_", "").replace("-", "").isalnum()
        else _literal(name)
    )


def format_toml(document):
    """Render the supported manifest value types for a structured form edit."""
    lines = []

    def table(keys, fields):
        if keys:
            lines.extend(["", "[" + ".".join(map(_key, keys)) + "]"])
        for name, value in fields.items():
            if not isinstance(value, dict):
                lines.append(f"{_key(name)} = {_literal(value)}")
        for name, value in fields.items():
            if isinstance(value, dict):
                table((*keys, name), value)

    table((), document)
    return "\n".join(lines) + "\n"


class SetupRevisions:
    def __init__(self, manifest):
        initial = load_manifest(manifest)
        self.workspace = initial.path.parent
        self.initial_id = uuid.uuid4().hex
        self.paths = {self.initial_id: initial.path}
        self.filter = initial.filter
        references = list(initial.references.values())
        if self.filter["mode"] == "file":
            references.append(self.filter["file"])
        self.assets = {(self.workspace / ref).resolve() for ref in references}
        self.initial = initial

    def resolve(self, revision_id, expected=None, *, raw=None):
        if revision_id not in self.paths:
            raise KeyError("unknown setup revision")
        path = self.paths[revision_id]
        if path.is_symlink() or path.resolve().parent != self.workspace:
            raise ValueError("revision no longer resides in the selected configuration directory")
        inputs = load_manifest(
            path,
            toml_bytes=raw,
            workspace=self.workspace,
            allowed_assets=self.assets,
            allowed_filter=self.filter,
        )
        if expected is not None and expected != inputs.revision_sha256:
            raise ValueError(f"{path}: reviewed inputs changed; reload the revision")
        return inputs

    def preview(self, revision_id):
        inputs = self.resolve(revision_id)
        return {
            "schema_version": "1.0.0",
            "revision_id": revision_id,
            "path": str(inputs.path),
            "toml_sha256": inputs.hashes["toml"],
            "revision_sha256": inputs.revision_sha256,
            "configuration_sha256": inputs.configuration_sha256,
            "toml": inputs.raw["toml"].decode("utf-8"),
            "configuration": inputs.configuration.model_dump(mode="json"),
            "map": inputs.city.model_dump(mode="json"),
            "map_sha256": inputs.hashes["map"],
            "roles": {
                r: {
                    "prompt": inputs.prompts[r],
                    "reference": inputs.references[r],
                    "sha256": inputs.hashes[r],
                }
                for r in ROLES
            },
        }

    def save(self, edit):
        base = self.resolve(edit.revision_id, edit.expected_hash)
        source = edit.toml
        if edit.models or edit.seed is not None:
            # Validate before interpreting field locations or rewriting presentation.
            self.resolve(edit.revision_id, raw=source.encode("utf-8"))
            doc = tomllib.loads(source)
            if edit.seed is not None:
                doc["scenario"]["seed"] = edit.seed
            for role, choice in edit.models.items():
                current = doc["scenario"]["inference"][role]
                if choice.endpoint != current["endpoint"]:
                    raise ValueError(
                        f"{role}: reload the selected endpoint before choosing its model"
                    )
                current.update(choice.model_dump())
                current["model_aliases"] = []
            source = format_toml(doc)
        raw = source.encode("utf-8")
        inputs = self.resolve(edit.revision_id, raw=raw)
        revision_id = uuid.uuid4().hex
        path = base.path.with_name(f"run-{revision_id}.toml")
        pending = path.with_suffix(".pending")
        with pending.open("xb") as stream:
            try:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
                os.link(pending, path)
            finally:
                pending.unlink()
        fd = os.open(self.workspace, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        self.paths[revision_id] = path
        return {
            "revision_id": revision_id,
            "path": str(path),
            "revision_sha256": inputs.revision_sha256,
        }
