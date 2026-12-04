"""Ollama model provenance and the byte-level chat contract shared by live runs and probes."""

from __future__ import annotations

import asyncio
import json

import httpx

from .audit import canonical
from .runtime import canonical_origin


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate model response field")
        result[key] = value
    return result


class ModelUnavailable(ValueError):
    """The configured service could not be reached to verify model behavior."""


class ModelIdentityError(ValueError):
    """An advertised model or returned model field differs from the frozen selection."""


def verification_for(role, settings, models):
    names = (settings.model, *settings.model_aliases)
    catalog = {}
    if models is not None:
        if not isinstance(models, list) or not all(isinstance(item, dict) for item in models):
            raise ModelIdentityError(f"{role} {settings.endpoint}: malformed /api/tags models")
        for name in names:
            matches = [item for item in models if name in (item.get("name"), item.get("model"))]
            if not matches and name == settings.model:
                raise ModelUnavailable(
                    f"{role} {settings.endpoint}: selected model {name!r} unavailable"
                )
            if len(matches) != 1 or matches[0].get("digest") != settings.model_digest:
                raise ModelIdentityError(
                    f"{role} {settings.endpoint}: missing, ambiguous or stale digest for {name!r}"
                )
            catalog[name] = settings.model_digest
    return {
        "status": "unprobed" if models is None else "verified",
        "endpoint": settings.endpoint,
        "model": settings.model,
        "digest": settings.model_digest,
        "catalog": catalog,
    }


async def read_catalog(client, settings, role):
    try:
        async with asyncio.timeout(settings.wall_request_timeout_seconds):
            response = await client.get(
                settings.endpoint.rstrip("/") + "/api/tags",
                timeout=settings.wall_request_timeout_seconds,
            )
            response.raise_for_status()
    except (httpx.HTTPError, TimeoutError) as exc:
        raise ModelUnavailable(
            f"{role} {settings.endpoint}: catalog unavailable ({type(exc).__name__})"
        ) from exc
    try:
        models = json.loads(response.content, object_pairs_hook=unique_fields)["models"]
        if not isinstance(models, list):
            raise TypeError
        return models
    except (TypeError, KeyError, ValueError) as exc:
        raise ModelIdentityError(f"{role} {settings.endpoint}: invalid /api/tags response") from exc


async def verify_models(settings, *, resident_active):
    evidence, catalogs = {}, {}
    async with httpx.AsyncClient() as client:
        for role in ("mayor", "resident"):
            config = getattr(settings, role)
            origin = canonical_origin(config.endpoint)
            models = None
            if role == "mayor" or resident_active:
                if origin not in catalogs:
                    catalogs[origin] = await read_catalog(client, config, role)
                models = catalogs[origin]
            evidence[role] = verification_for(role, config, models)
    return evidence


def provider_identity(envelope, verification):
    if "model" not in envelope:
        return {"status": "missing", "reported_model": None}
    name = envelope["model"]
    if not isinstance(name, str) or not name.strip():
        return {"status": "malformed", "reported_model": None}
    status = "mismatch"
    if (
        verification["status"] == "verified"
        and verification["catalog"].get(name) == verification["digest"]
    ):
        status = "exact" if name == verification["model"] else "alias"
    return {"status": status, "reported_model": name}


def check_provider(verification, payload):
    identity = payload["provider"]
    status = identity["status"]
    name = identity["reported_model"]
    if set(identity) != {"status", "reported_model"}:
        raise ValueError("unknown provider evidence field")
    if name is None:
        if status not in {"missing", "malformed", "unavailable"}:
            raise ValueError("missing reported model identity")
    elif provider_identity({"model": name}, verification) != identity:
        raise ValueError("provider identity differs from verified catalog")
    if payload["kind"] == "response" and status not in {"exact", "alias"}:
        raise ValueError("unverified model response")
    if (payload.get("cause") == "model_identity") != (
        status in {"missing", "malformed", "mismatch"}
    ):
        raise ValueError("provider identity differs from attempt disposition")


def options(settings):
    result = {
        "num_ctx": settings.context_tokens,
        "num_predict": settings.output_tokens,
        "temperature": settings.temperature,
        "seed": settings.backend_seed,
    }
    if settings.threads is not None:
        result["num_thread"] = settings.threads
    return result


def chat_body(settings, messages, schemas=None):
    body = {
        "model": settings.model,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": options(settings),
        "keep_alive": settings.keep_alive,
    }
    if schemas is not None:
        body["format"] = {
            "oneOf": [
                {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "action_type": {"const": action},
                        "targets": {
                            "type": "array",
                            "items": {"type": "string"},
                            "maxItems": 0 if action == "no_action" else 4,
                        },
                        "parameters": schema,
                    },
                    "required": ["action_type", "targets", "parameters"],
                }
                for action, schema in schemas.items()
            ]
        }
    return body


async def read_chat(client, settings, wire):
    async with client.stream(
        "POST",
        settings.endpoint.rstrip("/") + "/api/chat",
        content=wire,
        headers={"Content-Type": "application/json"},
        timeout=settings.wall_request_timeout_seconds,
    ) as response:
        response.raise_for_status()
        raw = bytearray()
        async for chunk in response.aiter_bytes():
            if len(raw) + len(chunk) > settings.output_tokens * 32 + 16384:
                raise ValueError("backend response exceeds byte bound")
            raw.extend(chunk)
    envelope = json.loads(raw, object_pairs_hook=unique_fields)
    if not isinstance(envelope, dict):
        raise TypeError("malformed backend envelope")
    canonical(envelope).encode("utf-8")
    return envelope


def chat_result(envelope):
    message = envelope.get("message")
    if (
        envelope.get("done") is not True
        or not isinstance(message, dict)
        or not isinstance(message.get("content"), str)
        or message.get("tool_calls")
    ):
        raise ValueError("malformed backend message")
    for field in ("eval_count", "prompt_eval_count"):
        count = envelope.get(field, 0)
        if type(count) is not int or count < 0:
            raise ValueError("malformed backend token count")
    return {
        "raw_response": message["content"],
        "output_tokens": envelope.get("eval_count", 0),
        "prompt_tokens": envelope.get("prompt_eval_count", 0),
    }
