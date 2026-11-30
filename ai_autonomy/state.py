"""Single-owner serializable world storage; callers receive detached projections."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class WorldState:
    run_id: str
    seed: int
    horizon: int
    sim_time: int = 0
    lifecycle: str = "initializing"
    terminal_reason: str | None = None
    terminal_evidence: list[dict] = field(default_factory=list)
    entities: dict[str, dict] = field(default_factory=dict)
    observations: dict[str, list[dict]] = field(default_factory=dict)
    memories: dict[str, list[dict]] = field(default_factory=dict)
    snapshots: dict[str, dict] = field(default_factory=dict)
    requests: dict[str, dict] = field(default_factory=dict)
    counters: dict[str, int] = field(default_factory=dict)
    random_counters: dict[str, int] = field(default_factory=dict)
    queue: list[dict] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    mayor_available: bool = True
    server_epoch: int = 0

    def to_dict(self) -> dict:
        return asdict(self)

    def allocate(self, kind: str) -> str:
        self.counters[kind] = self.counters.get(kind, 0) + 1
        return f"{self.run_id}/{kind}/{self.counters[kind]}"

    def add_entity(self, kind: str, **attributes: Any) -> str:
        if {"id", "kind", "removed"} & attributes.keys():
            raise ValueError("entity identity and tombstone fields are engine-owned")
        entity_id = self.allocate(kind)
        self.entities[entity_id] = {"id": entity_id, "kind": kind, "removed": False, **attributes}
        return entity_id

    def remove_entity(self, entity_id: str, cause: str) -> None:
        entity = self.entities[entity_id]
        entity.update(removed=True, removed_at=self.sim_time, removal_cause=cause)

    def random(self, stream: str) -> float:
        """Counter-based SHA-256 v1 streams, independent of audit counts/order."""
        index = self.random_counters.get(stream, 0)
        self.random_counters[stream] = index + 1
        raw = hashlib.sha256(f"rng-v1:{self.seed}:{stream}:{index}".encode()).digest()
        return int.from_bytes(raw[:8], "big") / 2**64
