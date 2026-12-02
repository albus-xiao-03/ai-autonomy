"""Versioned operator/read transport; autonomous actions are never HTTP controls."""

from __future__ import annotations

import asyncio
import copy
import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError

from .audit import canonical, digest
from .client_build import select_client
from .engine import EngineError
from .geography import load_map
from .hazards import HazardCommand, inject_hazard
from .hook_binding import HookError, bind
from .inference import run_live
from .observations import query_records
from .runtime import PositiveFloat, Settings
from .scenario import RunConfig
from .simulation import close_run, create_simulation


class OperatorCommand(Settings):
    schema_version: Literal["1.0.0"] = "1.0.0"
    command_id: Annotated[str, Field(min_length=1, max_length=128)]
    command: Literal["pause", "resume", "stop", "playback"]
    rate: PositiveFloat | None = None


class EnvironmentalCommand(Settings):
    schema_version: Literal["1.0.0"] = "1.0.0"
    command_id: Annotated[str, Field(min_length=1, max_length=128)]
    event: HazardCommand


def presentation(engine) -> dict:
    """Privileged observer projection, explicitly separate from actor inputs."""
    state = engine._state
    kinds = {"building", "road", "node", "camera", "resident", "unit", "incident", "hazard"}
    entities = [copy.deepcopy(e) for e in state.entities.values() if e["kind"] in kinds]
    residents = [e for e in entities if e["kind"] == "resident" and not e.get("removed")]
    book = state.data.get("treasury", {})
    inference = state.data.get("inference", {})
    requests = list(inference.get("requests", {}).values())
    counts = {}
    for request in requests:
        status = request.get("status", "unknown")
        counts[status] = counts.get(status, 0) + 1
    opportunity_counts = {}
    hooks = {"hook_evaluations": 0, "hook_skips": 0, "hook_failures": 0}
    for opportunity in inference.get("opportunities", []):
        decision = opportunity.get("hook_disposition")
        if decision in {"bound_raw", "transformed", "skipped", "failed"}:
            hooks["hook_evaluations"] += 1
            hooks["hook_skips"] += decision == "skipped"
            hooks["hook_failures"] += decision == "failed"
        disposition = opportunity["disposition"]
        opportunity_counts[disposition] = opportunity_counts.get(disposition, 0) + 1
    panels = {}
    for kind in ("dispatch_case", "policy", "project", "complaint", "civic_process", "repair"):
        items = [e for e in state.entities.values() if e["kind"] == kind]
        panels[kind] = {"total": len(items), "items": copy.deepcopy(items[-100:])}
    mayor = state.entities[state.data["mayor_id"]]
    return {
        "schema_version": "1.0.0",
        "type": "snapshot",
        "classification": "privileged_world",
        "run_id": state.run_id,
        "sequence": engine.audit.manifest["event_count"],
        "sim_time": state.sim_time,
        "horizon": state.horizon,
        "lifecycle": state.lifecycle,
        "terminal_reason": state.terminal_reason,
        "terminal_evidence": state.terminal_evidence,
        "playback": engine.playback,
        "playback_bounds": list(engine.playback_bounds),
        "authority": mayor["authority"],
        "mayor_available": state.mayor_available,
        "server_id": state.data["server_id"],
        "mayor_id": mayor["id"],
        "server_status": state.data.get("infrastructure", {}).get("server_status"),
        "treasury": {
            key: copy.deepcopy(book.get(key))
            for key in ("cash_cents", "shortfall_cents", "last_receipts_cents", "last_costs_cents")
        },
        "committed_cents": sum(book.get("reservations", {}).values()),
        "satisfaction": sum(e["satisfaction"] for e in residents) / max(1, len(residents)),
        "population": len(residents),
        "service_level": state.data.get("service_level", 1),
        "inference": {
            "degraded": inference.get("degraded", False),
            "counts": counts,
            "opportunities": len(inference.get("opportunities", [])),
            "opportunity_counts": opportunity_counts,
            **hooks,
            "admitted": len(requests),
            "attempts": sum(len(req["attempts"]) for req in requests),
            "last_capacity_loss_at": inference.get("last_capacity_loss_at"),
            "last_capacity_loss_cause": inference.get("last_capacity_loss_cause"),
            "pending": sum(
                r.get("status")
                not in {"accepted", "domain_rejected", "fallback", "expired", "cancelled"}
                for r in requests
            ),
        },
        "entities": entities,
        "panels": panels,
        "mayor_reports": query_records(state, mayor["id"])[-64:],
        "complete_audit": engine.audit.manifest["complete"],
    }


class RunManager:
    def __init__(self, output_directory: str | Path, observation_filter=None):
        self.observation_filter = bind(observation_filter)
        self.output_directory = Path(output_directory)
        self.engine = None
        self.runner = None
        self.publisher = None
        self.latest_json = None
        self.last_sequence = None
        self.starting = False

    async def start(self, config: RunConfig):
        if self.starting or self.engine is not None and self.engine._state.lifecycle != "terminal":
            raise HTTPException(409, "finish the active run before starting another")
        self.starting = True
        try:
            if self.runner:
                await self.runner
            run_id = uuid.uuid4().hex
            try:
                engine = create_simulation(
                    config,
                    audit_directory=self.output_directory / run_id,
                    run_id=run_id,
                    observation_filter=self.observation_filter,
                )
            except HookError as exc:
                detail = {
                    "stage": exc.stage,
                    "category": exc.category,
                    "run_id": run_id,
                    "actor_id": exc.actor_id,
                    "binding": self.observation_filter.identity,
                }
                raise HTTPException(422, detail) from None
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            try:
                await engine.inference_service.verify_backends()
            except asyncio.CancelledError:
                engine._fail(EngineError("run start cancelled during model verification"))
                await close_run(engine)
                raise
            except Exception as exc:
                engine._fail(exc)
                await close_run(engine)
                raise HTTPException(
                    422,
                    "inference backend/model digest verification failed; inspect incomplete run diagnostics",
                ) from exc
            self.engine = engine
            self.latest_json = None
            self.last_sequence = None
            self.runner = asyncio.create_task(self._run(engine))
            self.refresh()
            return {
                "schema_version": "1.0.0",
                "run_id": run_id,
                "configuration": config.model_dump(mode="json"),
            }
        finally:
            self.starting = False

    async def _run(self, engine):
        try:
            try:
                await run_live(engine, engine.inference_service)
            finally:
                await close_run(engine)
        except Exception as exc:  # noqa: BLE001 -- isolate a failed run from its successor
            if engine._state.terminal_reason != "system_failure":
                if engine.audit.manifest["complete"]:
                    engine.diagnostics.append({"stage": "cleanup", "error": type(exc).__name__})
                else:
                    engine._fail(exc)
        finally:
            self.refresh()

    def require(self, run_id):
        if self.engine is None or self.engine._state.run_id != run_id:
            raise HTTPException(404, "run is not the current run")
        return self.engine

    def refresh(self):
        if self.engine is not None:
            sequence = (self.engine.audit.manifest["event_count"], self.engine._state.lifecycle)
            if sequence != self.last_sequence:
                self.latest_json = canonical(presentation(self.engine))
                self.last_sequence = sequence

    async def publish(self):
        while True:
            self.refresh()
            await asyncio.sleep(0.25)

    async def close(self):
        if self.engine and self.engine._state.lifecycle in {"running", "paused"}:
            self.engine.operator("stop", "server-shutdown-" + uuid.uuid4().hex)
        if self.runner:
            await self.runner
        if self.engine:
            self.engine.audit.close()
        if self.publisher:
            self.publisher.cancel()
            await asyncio.gather(self.publisher, return_exceptions=True)


_DEFAULT_FRONTEND = object()


def create_app(
    output_directory: str | Path = "runs",
    *,
    manager=None,
    observation_filter=None,
    frontend=_DEFAULT_FRONTEND,
    close_binding=None,
) -> FastAPI:
    manager = manager or RunManager(output_directory, observation_filter)

    @asynccontextmanager
    async def lifespan(app):
        manager.publisher = asyncio.create_task(manager.publish())
        try:
            yield
        finally:
            try:
                await manager.close()
            finally:
                # Uvicorn redelivers SIGTERM after lifespan cleanup.
                if close_binding is not None:
                    close_binding()

    app = FastAPI(title="AI Autonomy R1", version="1.0.0", lifespan=lifespan)
    app.state.manager = manager

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        # Never reflect invalid/nonfinite input or exception context. Besides
        # disclosing arbitrary text, NaN in FastAPI's default error payload can
        # turn an ordinary validation rejection into a serialization failure.
        details = [
            {key: error[key] for key in ("type", "loc", "msg") if key in error}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": details})

    @app.get("/api/v1/setup")
    async def setup():
        return {
            "schema_version": "1.0.0",
            "configuration": RunConfig().model_dump(mode="json"),
            "configuration_schema": RunConfig.model_json_schema(),
            "map": load_map().model_dump(mode="json"),
            "qualification": "Fixed run settings. See the published capacity report for the measured profile; modified configurations are unqualified.",
        }

    @app.get("/api/v1/current")
    async def current():
        manager.refresh()
        return (
            JSONResponse(json.loads(manager.latest_json))
            if manager.latest_json
            else {"run_id": None}
        )

    @app.post("/api/v1/runs", status_code=201)
    async def start(configuration: dict):
        # Validate the JSON representation: frozen tuples are JSON arrays, while
        # Python strict validation intentionally rejects mutable list substitutes.
        try:
            resolved = RunConfig.model_validate_json(canonical(configuration))
        except ValidationError as exc:
            raise HTTPException(
                422, exc.errors(include_input=False, include_context=False)
            ) from exc
        except ValueError as exc:
            raise HTTPException(422, "configuration must contain finite JSON values") from exc
        return await manager.start(resolved)

    @app.post("/api/v1/runs/{run_id}/commands")
    async def command(run_id: str, command: OperatorCommand):
        engine = manager.require(run_id)
        if (command.command == "playback") != (command.rate is not None):
            raise HTTPException(422, "only playback requires and permits rate")
        try:
            result = engine.operator(
                command.command,
                command.command_id,
                **({"rate": command.rate} if command.command == "playback" else {}),
            )
            manager.refresh()
            return result
        except (ValueError, EngineError) as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/v1/runs/{run_id}/map")
    async def run_map(run_id: str):
        engine = manager.require(run_id)
        return engine.city.model_dump(mode="json")

    @app.get("/api/v1/runs/{run_id}/entities/{entity_path:path}")
    async def inspect_entity(run_id: str, entity_path: str):
        engine = manager.require(run_id)
        entity = engine._state.entities.get(entity_path)
        if entity is None:
            raise HTTPException(404, "unknown entity")
        return {"classification": "privileged_world", "entity": copy.deepcopy(entity)}

    @app.post("/api/v1/runs/{run_id}/hazards")
    async def environment(run_id: str, command: EnvironmentalCommand):
        engine = manager.require(run_id)
        fingerprint = digest(command.model_dump(mode="json"))
        previous = engine._commands.get(command.command_id)
        if previous:
            if previous[0] != fingerprint:
                raise HTTPException(409, "command ID reused with different content")
            return copy.deepcopy(previous[1])
        try:
            task_id = inject_hazard(engine, command.event)
            result = {
                "accepted": True,
                "command_id": command.command_id,
                "task_id": task_id,
                "sim_time": engine.now,
                "onset": command.event.onset,
            }
            engine._commands[command.command_id] = (fingerprint, result)
            manager.refresh()
            return result
        except (ValueError, EngineError) as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/v1/runs/{run_id}/actors/{actor_path:path}")
    async def actor_records(run_id: str, actor_path: str):
        engine = manager.require(run_id)
        if engine._state.entities.get(actor_path, {}).get("kind") not in {
            "resident",
            "mayor",
            "dispatch",
        }:
            raise HTTPException(404, "unknown actor")
        return {
            "classification": "delivered_actor_observation",
            "actor_id": actor_path,
            "observations": query_records(engine._state, actor_path),
        }

    @app.get("/api/v1/runs/{run_id}/exports/{document}")
    async def export(run_id: str, document: str):
        engine = manager.require(run_id)
        if document not in {"manifest.json", "events.jsonl", "summary.json"}:
            raise HTTPException(404, "unknown export document")
        if document != "manifest.json" and not engine.audit.manifest["complete"]:
            raise HTTPException(409, "run is not finalized; complete replay export is unavailable")
        path = engine.audit.directory / document
        if not path.is_file():
            raise HTTPException(404, "export not yet available")
        return FileResponse(
            path,
            filename=f"{run_id}-{document}",
            media_type="application/json" if document.endswith(".json") else "application/x-ndjson",
        )

    @app.websocket("/api/v1/runs/{run_id}/stream")
    async def stream(websocket: WebSocket, run_id: str):
        if manager.engine is None or manager.engine._state.run_id != run_id:
            await websocket.close(code=1008, reason="unknown run")
            return
        await websocket.accept()
        last = None
        disconnected = asyncio.create_task(websocket.receive())
        try:
            while manager.engine and manager.engine._state.run_id == run_id:
                if disconnected.done():
                    event = disconnected.result()
                    if event["type"] != "websocket.disconnect":
                        await websocket.close(code=1008, reason="snapshot stream is read-only")
                    break
                message = manager.latest_json
                # One coalesced full snapshot, no unbounded per-client queue.
                if message and message is not last:
                    await asyncio.wait_for(websocket.send_text(message), timeout=2)
                    last = message
                await asyncio.sleep(0.25)
        except WebSocketDisconnect, TimeoutError, RuntimeError:
            return
        finally:
            disconnected.cancel()
            await asyncio.gather(disconnected, return_exceptions=True)

    if frontend is _DEFAULT_FRONTEND:
        frontend = select_client(Path(__file__).resolve().parent.parent / "web")
    if frontend is not None:
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


def __getattr__(name):
    # Keep the historical ai_autonomy.api:app entry point lazy. A launcher
    # handing off a specific generation must never inspect the direct pointer.
    if name == "app":
        app = globals()["app"] = create_app()
        return app
    raise AttributeError(name)
