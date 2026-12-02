"""Evaluate installed consumers against a verified wheel overlay using public PEP 508 APIs."""

import json
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit, urlunsplit

from .runtime_lock import DIGEST, hash_file, normalized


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


def archive_hashes(origin):
    archive = origin.get("archive_info")
    if not isinstance(archive, dict):
        return {}
    hashes = archive.get("hashes", {})
    if not isinstance(hashes, dict):
        return {}
    if "hash" in archive:
        legacy = archive["hash"]
        if not isinstance(legacy, str):
            return {}
        algorithm, separator, value = legacy.partition("=")
        if not separator or not algorithm or not value or hashes.get(algorithm, value) != value:
            return {}
        hashes = {**hashes, algorithm: value}
    digest = hashes.get("sha256")
    return hashes if isinstance(digest, str) and DIGEST.fullmatch(digest) else {}


def satisfies(requirement, provider):
    if not provider:
        return False
    if requirement.url is None:
        return requirement.specifier.contains(provider["version"], prereleases=True)
    info = provider["origin"]
    if not info:
        return False
    requested = urlsplit(requirement.url)
    fragment = parse_qs(requested.fragment)
    if fragment.get("subdirectory", [None]) != [info.get("subdirectory")]:
        return False
    if "+" in requested.scheme:
        vcs, transport = requested.scheme.split("+", 1)
        repository, _, revision = requested.path.partition("@")
        base = urlunsplit((transport, requested.netloc, repository, requested.query, ""))
        recorded = info.get("vcs_info", {})
        immutable = recorded.get("commit_id")
        if (
            vcs != recorded.get("vcs")
            or not immutable
            or origin_key(base) != origin_key(info["url"])
        ):
            return False
        if revision == immutable:
            return True
        # A requested branch is evidence for that checkout's recorded commit.
        # A locked wheel has no VCS identity unless its provenance proves one.
        return not revision or revision == recorded.get("requested_revision")
    if origin_key(requirement.url) != origin_key(info["url"]):
        return False
    if "dir_info" in info:
        return requested.scheme == "file" and Path(unquote(requested.path)).is_dir()
    hashes = archive_hashes(info)
    digest = hashes.get("sha256")
    if not digest:
        return False
    from hashlib import algorithms_guaranteed

    for algorithm in algorithms_guaranteed.intersection(fragment):
        if fragment[algorithm] != [hashes.get(algorithm)]:
            return False
    if requested.scheme == "file":
        path = Path(unquote(requested.path))
        if path.is_file():
            return hash_file(path) == digest
        return fragment.get("sha256") == [digest]
    return True


def evaluate(inventory):
    from packaging.requirements import InvalidRequirement, Requirement

    extras = defaultdict(set)
    parsed = {}
    for name, provider in inventory.items():
        try:
            parsed[name] = [Requirement(value) for value in provider["requires"]]
        except InvalidRequirement:
            raise ValueError(f"{name} has an invalid dependency declaration") from None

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
            current_hash = archive_hashes(installed_origin).get("sha256")
            target_hash = archive_hashes(proposed[provider]["origin"])["sha256"]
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
