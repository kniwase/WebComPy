#!/usr/bin/env python3
"""Verify built WebComPy wheels and source distributions prior to publication.

Inspects built ``.whl`` and ``.tar.gz`` archives for all four workspace
distributions (metadata, lockstep internal dependency pins, README, LICENSE,
``py.typed``, core CSS/stub/template assets) and optionally installs the built
wheels into a clean isolated virtual environment to smoke-test imports and CLI
entry points.

Usage:
    python3 scripts/verify_built_distributions.py --version 0.0.14 --dist-dir dist
    python3 scripts/verify_built_distributions.py --version 0.0.14 --dist-dir .tmp/dist --no-deps
    python3 scripts/verify_built_distributions.py --version 0.0.14 --dist-dir .tmp/dist --skip-install
"""

from __future__ import annotations

import argparse
import email.parser
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

DISTRIBUTIONS: dict[str, str] = {
    "webcompy": "webcompy",
    "webcompy-server": "webcompy_server",
    "webcompy-cli": "webcompy_cli",
    "webcompy-testing": "webcompy_testing",
}
DISTRIBUTION_NAMES = frozenset(DISTRIBUTIONS)
_REQ_NAME_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[A-Za-z0-9._,-]+\])?")


def _normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _check_internal_requires(dist_name: str, requires: list[str], expected_version: str) -> list[str]:
    errors: list[str] = []
    for req in requires:
        head = req.split(";", 1)[0].strip()
        match = _REQ_NAME_RE.match(head)
        if match is None:
            continue
        dep_name = _normalize_name(match.group(1))
        extras = match.group(2) or ""
        if dep_name in DISTRIBUTION_NAMES and head != f"{dep_name}{extras}=={expected_version}":
            errors.append(f"{dist_name}: Requires-Dist {req!r} must pin '{dep_name}{extras}=={expected_version}'")
    return errors


def verify_archives(dist_dir: Path, expected_version: str) -> tuple[list[Path], list[str]]:
    """Inspect wheel and sdist archives for all four distributions.

    Checks metadata, lockstep internal pins, license/README/``py.typed``, core
    assets, and ``webcompy-server`` TypeScript runtime bundles (manifest
    existence, SHA-256 checksum parity, and absence of ``.js.map`` files).

    Args:
        dist_dir: Directory containing per-package subdirectories ``<dist>/``.
        expected_version: Expected PEP 440 distribution version.

    Returns:
        Tuple of discovered wheel paths and human-readable validation errors.

    """
    wheels: list[Path] = []
    errors: list[str] = []

    for dist_name, import_name in DISTRIBUTIONS.items():
        pkg_dir = dist_dir / dist_name
        if not pkg_dir.is_dir():
            errors.append(f"{dist_name}: missing distribution directory {pkg_dir}")
            continue
        found_wheels = sorted(pkg_dir.glob("*.whl"))
        found_sdists = sorted(pkg_dir.glob("*.tar.gz"))
        if len(found_wheels) != 1:
            errors.append(f"{dist_name}: expected exactly 1 .whl in {pkg_dir}, found {len(found_wheels)}")
            continue
        if len(found_sdists) != 1:
            errors.append(f"{dist_name}: expected exactly 1 .tar.gz in {pkg_dir}, found {len(found_sdists)}")
            continue

        wheel_path = found_wheels[0]
        sdist_path = found_sdists[0]
        wheels.append(wheel_path)

        with zipfile.ZipFile(wheel_path) as zf:
            names = zf.namelist()
            if f"{import_name}/py.typed" not in names:
                errors.append(f"{wheel_path.name}: missing {import_name}/py.typed")
            if not any(name.endswith("/licenses/LICENSE") for name in names):
                errors.append(f"{wheel_path.name}: missing dist-info/licenses/LICENSE")
            if dist_name == "webcompy":
                required_core = (
                    "webcompy/template/__init__.py",
                    "webcompy/ui/_styles/tokens.css",
                    "webcompy/ports/_browser/_raw.pyi",
                    "webcompy/plugin/__init__.pyi",
                )
                for req_path in required_core:
                    if req_path not in names:
                        errors.append(f"{wheel_path.name}: missing required core asset {req_path}")
            if dist_name == "webcompy-server":
                for name in names:
                    if name.endswith(".js.map"):
                        errors.append(f"{wheel_path.name}: forbidden source map {name} found in wheel")
                required_runtime = ("main.js", "pre-paint.js", "worker-entry.js")
                manifest_entry = "webcompy_server/_runtime/manifest.json"
                if manifest_entry not in names:
                    errors.append(f"{wheel_path.name}: missing required runtime asset {manifest_entry}")
                for logical in required_runtime:
                    entry_path = f"webcompy_server/_runtime/{logical}"
                    if entry_path not in names:
                        errors.append(f"{wheel_path.name}: missing required runtime asset {entry_path}")
                if manifest_entry in names:
                    try:
                        manifest = json.loads(zf.read(manifest_entry).decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                        errors.append(f"{wheel_path.name}: invalid {manifest_entry}: {exc}")
                    else:
                        if not isinstance(manifest, dict):
                            errors.append(f"{wheel_path.name}: {manifest_entry} must be a JSON object")
                        else:
                            for logical in required_runtime:
                                if logical not in manifest:
                                    errors.append(f"{wheel_path.name}: {manifest_entry} missing entry {logical!r}")
                            for logical, hashed in manifest.items():
                                if not isinstance(logical, str) or not isinstance(hashed, str):
                                    errors.append(
                                        f"{wheel_path.name}: {manifest_entry} entries must map strings to strings"
                                    )
                                    continue
                                entry_path = f"webcompy_server/_runtime/{logical}"
                                if entry_path not in names:
                                    errors.append(
                                        f"{wheel_path.name}: {manifest_entry} references missing {entry_path}"
                                    )
                                    continue
                                data = zf.read(entry_path)
                                digest = hashlib.sha256(data).hexdigest()[:8]
                                stem = logical.removesuffix(".js")
                                expected_hashed = f"{stem}.{digest}.js"
                                if hashed != expected_hashed:
                                    errors.append(
                                        f"{wheel_path.name}: runtime bundle {logical} is stale "
                                        f"(manifest has {hashed!r}, computed sha256 hash expects {expected_hashed!r})"
                                    )
            meta_entries = [name for name in names if name.endswith(".dist-info/METADATA")]
            if len(meta_entries) != 1:
                errors.append(f"{wheel_path.name}: expected 1 METADATA entry, found {len(meta_entries)}")
            else:
                msg = email.parser.Parser().parsestr(zf.read(meta_entries[0]).decode("utf-8"))
                if msg["Version"] != expected_version:
                    errors.append(f"{wheel_path.name}: METADATA Version {msg['Version']!r} != {expected_version!r}")
                if msg["License-Expression"] != "MIT":
                    errors.append(f"{wheel_path.name}: License-Expression {msg['License-Expression']!r} != 'MIT'")
                payload = msg.get_payload()
                if not isinstance(payload, str) or not payload.strip():
                    errors.append(f"{wheel_path.name}: METADATA README description is empty")
                errors.extend(
                    _check_internal_requires(wheel_path.name, msg.get_all("Requires-Dist") or [], expected_version)
                )

        with tarfile.open(sdist_path, "r:gz") as tf:
            names = tf.getnames()
            if dist_name == "webcompy-server":
                for name in names:
                    if name.endswith(".js.map"):
                        errors.append(f"{sdist_path.name}: forbidden source map {name} found in sdist")
            if not any(name.endswith("/README.md") for name in names):
                errors.append(f"{sdist_path.name}: missing README.md")
            if not any(name.endswith("/LICENSE") for name in names):
                errors.append(f"{sdist_path.name}: missing LICENSE")
            if not any(name.endswith(f"/{import_name}/py.typed") for name in names):
                errors.append(f"{sdist_path.name}: missing {import_name}/py.typed")
            pkg_infos = [name for name in names if name.endswith("/PKG-INFO") and name.count("/") == 1]
            if len(pkg_infos) != 1:
                errors.append(f"{sdist_path.name}: expected 1 top-level PKG-INFO, found {len(pkg_infos)}")
            else:
                extracted = tf.extractfile(pkg_infos[0])
                if extracted is None:
                    errors.append(f"{sdist_path.name}: unreadable PKG-INFO")
                else:
                    msg = email.parser.Parser().parsestr(extracted.read().decode("utf-8"))
                    if msg["Version"] != expected_version:
                        errors.append(f"{sdist_path.name}: PKG-INFO Version {msg['Version']!r} != {expected_version!r}")
                    if msg["License-Expression"] != "MIT":
                        errors.append(f"{sdist_path.name}: License-Expression {msg['License-Expression']!r} != 'MIT'")
                    payload = msg.get_payload()
                    if not isinstance(payload, str) or not payload.strip():
                        errors.append(f"{sdist_path.name}: PKG-INFO README description is empty")
                    errors.extend(
                        _check_internal_requires(sdist_path.name, msg.get_all("Requires-Dist") or [], expected_version)
                    )

    return wheels, errors


def smoke_test_install(wheels: list[Path], expected_version: str, *, no_deps: bool = False) -> list[str]:
    """Install built wheels into an isolated venv and verify imports and CLI help.

    Args:
        wheels: Built wheel file paths for all four distributions.
        expected_version: Expected ``webcompy.__version__`` string.
        no_deps: Install wheels with ``--no-deps`` (for offline environments).

    Returns:
        List of error messages (empty when all smoke checks pass).

    """
    errors: list[str] = []
    with tempfile.TemporaryDirectory(prefix="webcompy-dist-smoke-") as tmp_dir:
        venv_dir = Path(tmp_dir) / "venv"
        venv_res = subprocess.run(["uv", "venv", str(venv_dir)], capture_output=True, text=True, check=False)
        if venv_res.returncode != 0:
            return [f"uv venv failed: {venv_res.stderr.strip() or venv_res.stdout.strip()}"]

        venv_python = venv_dir / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        install_cmd = ["uv", "pip", "install", "--python", str(venv_python)]
        if no_deps:
            install_cmd.append("--no-deps")
        else:
            for wheel in wheels:
                install_cmd.extend(["--find-links", str(wheel.parent)])
        install_cmd.extend(str(wheel) for wheel in wheels)

        install_res = subprocess.run(install_cmd, capture_output=True, text=True, check=False)
        if install_res.returncode != 0:
            return [f"uv pip install failed: {install_res.stderr.strip() or install_res.stdout.strip()}"]

        check_code = (
            "import sys, webcompy\n"
            "assert 'webcompy.data' not in sys.modules, 'webcompy.data must not be imported eagerly by webcompy'\n"
            "assert 'sqlite3' not in sys.modules, 'sqlite3 must not be imported eagerly by webcompy'\n"
            "import webcompy.data\n"
            "from webcompy.ui._styles import get_styles_files\n"
            f"assert webcompy.__version__ == {expected_version!r}, webcompy.__version__\n"
            "assert 'tokens.css' in get_styles_files()\n"
            "assert 'sqlite3' not in sys.modules, 'sqlite3 must not be imported eagerly by webcompy.data'\n"
        )
        if not no_deps:
            check_code += (
                "import webcompy_server, webcompy_cli, webcompy_testing, webcompy_server.data\n"
                "from webcompy_server import create_prebuilt_asgi_app\n"
                "from webcompy_cli import generate_static_site\n"
                "from webcompy_testing import TestRenderer\n"
                "from webcompy_server.data import AsyncClientConnection, DBAPIConnection, DataServerPlugin, SQLiteConnection\n"
                "for _drv in ('pyarrow', 'sqlite3', 'sqlalchemy', 'duckdb', 'snowflake'):\n"
                "    assert _drv not in sys.modules, f'{_drv} must not be imported eagerly by webcompy_server.data'\n"
            )
        import_res = subprocess.run([str(venv_python), "-c", check_code], capture_output=True, text=True, check=False)
        if import_res.returncode != 0:
            errors.append(f"clean-venv import check failed: {import_res.stderr.strip() or import_res.stdout.strip()}")

        if not no_deps:
            cli_res = subprocess.run(
                [str(venv_python), "-m", "webcompy", "--help"], capture_output=True, text=True, check=False
            )
            if cli_res.returncode != 0:
                errors.append(f"python -m webcompy --help failed: {cli_res.stderr.strip() or cli_res.stdout.strip()}")
            elif "https://webcompy.net/llms.txt" not in cli_res.stdout:
                errors.append("python -m webcompy --help output missing https://webcompy.net/llms.txt")

    return errors


def main(argv: list[str] | None = None) -> int:
    """Entry point for built-distribution verification.

    Args:
        argv: Optional argument vector override.

    Returns:
        Process exit code: 0 when all checks pass, 1 on any violation.

    """
    parser = argparse.ArgumentParser(description="Verify built WebComPy wheels and sdists before publishing.")
    parser.add_argument("--version", required=True, help="expected PEP 440 version string")
    parser.add_argument(
        "--dist-dir", type=Path, required=True, help="root dist directory containing per-package folders"
    )
    parser.add_argument(
        "--skip-install", action="store_true", help="skip isolated virtual-environment install smoke test"
    )
    parser.add_argument(
        "--no-deps", action="store_true", help="install built wheels with --no-deps (offline smoke check)"
    )
    args = parser.parse_args(argv)

    wheels, errors = verify_archives(args.dist_dir, args.version)
    if not errors and not args.skip_install:
        errors.extend(smoke_test_install(wheels, args.version, no_deps=args.no_deps))

    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 1
    mode = (
        "archives only"
        if args.skip_install
        else ("archives + offline wheel import" if args.no_deps else "archives + full clean-venv smoke")
    )
    print(f"OK: verified all {len(DISTRIBUTIONS)} distributions at {args.version} ({mode})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
