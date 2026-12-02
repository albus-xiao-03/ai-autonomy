"""Evaluate installed consumers against a verified wheel overlay using public PEP 508 APIs."""

import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit, urlunsplit

from .runtime_lock import hash_file, normalized


def distribution(dist):
    raw = dist.read_text("direct_url.json")
    return {
        "version": dist.version,
        "requires": dist.requires or [],
        "extras": dist.metadata.get_all("Provides-Extra") or [],
        "origin": json.loads(raw) if raw else {},
    }


def origin_key(url):
    parsed = urlsplit(url)
    if parsed.scheme == "file" and parsed.netloc in {"", "localhost"}:
        return Path(unquote(parsed.path)).resolve().as_uri()
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, parsed.query, ""))


def satisfies(requirement, provider):
    if not provider:
        return False
    if requirement.url is None:
        return requirement.specifier.contains(provider["version"], prereleases=True)
    info = provider["origin"]
    if not info or origin_key(requirement.url) != origin_key(info["url"]):
        return False
    fragment = parse_qs(urlsplit(requirement.url).fragment)
    if fragment.get("subdirectory", [None]) != [info.get("subdirectory")]:
        return False
    hashes = info.get("archive_info", {}).get("hashes", {})
    digest = hashes.get("sha256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        return False
    if "sha256" in fragment and fragment["sha256"] != [digest]:
        return False
    if urlsplit(requirement.url).scheme == "file":
        path = Path(unquote(urlsplit(requirement.url).path))
        return path.is_file() and hash_file(path) == digest
    return True


def evaluate(inventory):
    from packaging.requirements import Requirement

    extras = defaultdict(set)
    parsed = {
        name: [Requirement(value) for value in p["requires"]] for name, p in inventory.items()
    }

    def active(consumer, requirement):
        return not requirement.marker or any(
            requirement.marker.evaluate({"extra": extra}) for extra in ("", *extras[consumer])
        )

    changed = True
    while changed:
        changed = False
        for name, requirements in parsed.items():
            for req in requirements:
                requested = extras[normalized(req.name)]
                if req.extras - requested and active(name, req):
                    requested.update(req.extras)
                    changed = True

    edges = {}
    conditional = []
    for name, requirements in parsed.items():
        for req in requirements:
            provider = normalized(req.name)
            if not active(name, req):
                if req.marker and "extra" in str(req.marker):
                    for extra in inventory[name]["extras"]:
                        if req.marker.evaluate({"extra": extra}):
                            conditional.append(
                                {
                                    "consumer": name,
                                    "extra": extra,
                                    "provider": provider,
                                    "constraint": str(req.specifier),
                                }
                            )
                continue
            # Diagnostics and persistent keys must never expose a credential from a URL.
            if req.url:
                from hashlib import sha256

                label = "origin " + sha256(req.url.encode()).hexdigest()[:16]
            else:
                label = str(req.specifier)
            key = json.dumps([name, provider, label])
            edges[key] = (satisfies(req, inventory.get(provider)), bool(req.url))
    return edges, conditional


def project(before, proposed, repair, baseline=None):
    after = before | proposed
    before_edges, _ = evaluate(before)
    after_edges, conditional = evaluate(after)
    observed = {key: value for key, (value, _) in before_edges.items()}
    previous = observed if baseline is None else baseline
    for key, (ok, by_url) in after_edges.items():
        consumer, provider, constraint = json.loads(key)
        if by_url and provider in proposed:
            installed_origin = before.get(provider, {}).get("origin", {})
            current_hash = installed_origin.get("archive_info", {}).get("hashes", {}).get("sha256")
            target_hash = proposed[provider]["origin"]["archive_info"]["hashes"]["sha256"]
            if (
                not ok
                or provider in repair
                or not observed.get(key, False)
                or current_hash != target_hash
            ):
                raise ValueError(
                    f"{consumer} requires verified {provider} {constraint}, installed archive "
                    f"{current_hash or 'unverified'}, proposed {target_hash}. "
                    "Keep the installed origin or change the consumer requirement"
                )
        if not ok:
            prior = before.get(provider, {}).get("version", "absent")
            future = after.get(provider, {}).get("version", "absent")
            msg = (
                f"{consumer} requires {provider} {constraint}, installed {prior}, proposed {future}"
            )
            if consumer in proposed or previous.get(key, True):
                raise ValueError(msg + ". Reconcile the consumer requirement before installing")
            print("Pre-existing dependency warning:", msg, flush=True)
    return observed, conditional
