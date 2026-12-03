"""Build, validate and pin the operator's client independently of live servers."""

from __future__ import annotations

import fcntl
import json
import os
import re
import shutil
import subprocess
import tempfile
import uuid
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

from .stages import run_stage

BUILD_DIRECTORY = ".launcher-builds"


def _srcset_urls(value):
    # A candidate URL may contain commas (notably data: and encoded images).
    # Its optional density/width descriptor ends at the next candidate separator.
    candidates = value.lstrip(" ,\t\n\r\f")
    while candidates:
        parts = candidates.split(maxsplit=1)
        url = parts[0]
        rest = parts[1] if len(parts) > 1 else ""
        yield url.rstrip(",")
        if not url.endswith(","):
            _, _, rest = rest.partition(",")
        candidates = rest.lstrip(" ,\t\n\r\f")


class ClientReferences(HTMLParser):
    def __init__(self):
        super().__init__()
        self.base = None
        self.references = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "base" and self.base is None and attrs.get("href"):
            self.base = attrs["href"]
        if tag == "link":
            if not set((attrs.get("rel") or "").lower().split()) & {
                "stylesheet",
                "preload",
                "modulepreload",
                "icon",
                "manifest",
                "apple-touch-icon",
            }:
                return
            values = [attrs.get("href"), *_srcset_urls(attrs.get("imagesrcset") or "")]
        elif tag in {"image", "use"}:
            values = [attrs.get("href") or attrs.get("xlink:href")]
        else:
            values = [attrs.get("src")]
            if tag in {"img", "source"}:
                values.extend(_srcset_urls(attrs.get("srcset") or ""))
            if tag == "video":
                values.append(attrs.get("poster"))
            if tag == "object":
                values.append(attrs.get("data"))
        module = tag == "script" and (attrs.get("type") or "").strip().lower() == "module"
        self.references.extend((url, module) for url in values if url)

    def local_assets(self):
        for value, module in self.references:
            # Fragment-only SVG references live in the document itself.
            url = urlsplit(urljoin(self.base or "", value))
            if not url.scheme and not url.netloc and url.path and not value.startswith("#"):
                yield unquote(url.path).lstrip("/"), module


def validate_client(directory):
    directory = directory.resolve(strict=True)
    index = directory / "index.html"
    if not index.resolve().is_relative_to(directory):
        raise ValueError("index.html escapes this build")
    refs = ClientReferences()
    refs.feed(index.read_text(encoding="utf-8"))
    refs.close()
    assets = list(refs.local_assets())
    if not any(module for _, module in assets):
        raise ValueError("index.html has no local module entry")
    for name, _ in assets:
        target = (directory / name).resolve(strict=True)
        if not target.is_relative_to(directory) or not target.is_file():
            raise ValueError(f"invalid client asset: {name}")
        with target.open("rb") as asset:
            if not asset.read(1):
                raise ValueError(f"empty client asset: {name}")


def npm_preflight(root):
    engines = json.loads((root / "web/package.json").read_text())["engines"]
    binaries = {}
    for tool in ("node", "npm"):
        executable = shutil.which(tool)
        required = engines[tool]
        if not executable:
            raise ValueError(f"{tool} absent from PATH; install {tool} {required}")
        executable = str(Path(executable).absolute())
        detected = subprocess.check_output([executable, "--version"], text=True).strip()
        # The engine declarations are alternatives of exact version pins.
        if detected.removeprefix("v") not in (pin.strip() for pin in required.split("||")):
            raise ValueError(f"detected {tool} {detected}; use {tool} {required} on PATH")
        binaries[tool] = executable
    return binaries["npm"]


def build_client(root, npm, usage_fd):
    web = root / "web"
    builds = web / BUILD_DIRECTORY
    checkout_fd = os.open(web, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(checkout_fd, fcntl.LOCK_EX)
        builds.mkdir(exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix="staging-", dir=builds))
        env = {
            key: value
            for key, value in os.environ.items()
            if key.lower()
            not in {
                "node_env",
                "npm_config_omit",
                "npm_config_include",
                "npm_config_optional",
                "npm_config_production",
                "npm_config_only",
                "npm_config_also",
                "npm_config_global",
                "npm_config_prefix",
                "npm_config_ignore_scripts",
                "npm_config_bin_links",
            }
        }
        # npm executes package scripts with web/ as the working directory.
        # Keep PATH entries relative to the directory the operator invoked us from.
        env["PATH"] = os.pathsep.join(os.path.abspath(path) for path in os.get_exec_path(env))
        for stage, args in (
            (
                "npm install",
                [
                    "ci",
                    "--ignore-scripts",
                    "--no-audit",
                    "--no-fund",
                    "--include=dev",
                    "--include=optional",
                    "--bin-links=true",
                ],
            ),
            ("frontend build", ["run", "build", "--", "--outDir", str(staging)]),
        ):
            try:
                run_stage(
                    [npm, "--prefix", str(web), *args],
                    cwd=root,
                    env=env,
                    locks=(usage_fd, checkout_fd),
                )
            except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
                raise RuntimeError(f"{stage} failed: {exc}") from exc
        validate_client(staging)
        generation = builds / ("generation-" + uuid.uuid4().hex)
        staging.rename(generation)
        return generation
    finally:
        os.close(checkout_fd)


def _generation(web, name):
    if not re.fullmatch(r"generation-[a-f0-9]{32}", name):
        raise ValueError("invalid launcher client generation identifier")
    path = web / BUILD_DIRECTORY / name
    if path.resolve(strict=True).parent != (web / BUILD_DIRECTORY).resolve(strict=True):
        raise ValueError("client generation escapes build directory")
    return path.resolve(strict=True)


def select_client(web, generation=None):
    if generation is not None:
        selected = _generation(web, generation)
        validate_client(selected)
        return selected
    if (web / "dist").is_dir():
        return (web / "dist").resolve()
    try:
        name = (web / BUILD_DIRECTORY / "current").read_text().strip()
    except FileNotFoundError:
        return None
    return _generation(web, name)


def publish_client(generation):
    temp = generation.parent / (".current-" + uuid.uuid4().hex)
    with temp.open("x") as pointer:
        pointer.write(generation.name + "\n")
    temp.replace(generation.parent / "current")
