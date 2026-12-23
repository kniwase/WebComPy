"""Demoted SSG-output checks: wheel filenames, manifest wiring, and transfer payload shape."""

from __future__ import annotations

import html as html_module
import json
import os
import pathlib
import re
import subprocess
import sys
import zipfile

import pytest

E2E_CORE_DIR = pathlib.Path(__file__).resolve().parent.parent.parent.parent / "e2e" / "core"
_WHEEL_FILENAME_RE = re.compile(r"\w+-0\+sha\.[0-9a-f]{8}\.zip")
_MANIFEST_RE = re.compile(r'<script type="application/json" id="wc-manifest">(.*?)</script>', re.DOTALL)
_TRANSFER_RE = re.compile(r'<script type="application/json" id="__webcompy_data__">(.*?)</script>', re.DOTALL)


def _generate(dist_dir: pathlib.Path, extra_args: list[str]) -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(E2E_CORE_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        [sys.executable, "-m", "webcompy", "generate", "--dist", str(dist_dir), *extra_args],
        cwd=str(E2E_CORE_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"generate failed:\nstdout: {result.stdout}\nstderr: {result.stderr}"
    assert dist_dir.exists()


@pytest.fixture(scope="module")
def static_dist(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    dist_dir = tmp_path_factory.mktemp("static-dist") / "dist"
    _generate(dist_dir, [])
    return dist_dir


@pytest.fixture(scope="module")
def split_dist(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    dist_dir = tmp_path_factory.mktemp("split-dist") / "dist"
    _generate(dist_dir, ["--wheel-mode", "split"])
    return dist_dir


def _app_wheels(dist_dir: pathlib.Path) -> list[pathlib.Path]:
    wheel_dir = dist_dir / "_webcompy-app-package"
    assert wheel_dir.exists(), f"Wheel dir not created: {wheel_dir}"
    wheels = sorted(wheel_dir.glob("*.zip"))
    assert wheels, f"Expected at least 1 archive, found none: {wheel_dir}"
    return wheels


def _manifest(html_content: str) -> dict:
    match = _MANIFEST_RE.search(html_content)
    assert match is not None
    return json.loads(match.group(1))


@pytest.mark.spec("TEST-WHEEL-004")
def test_wheel_filename_has_content_hash_and_is_referenced(static_dist: pathlib.Path) -> None:
    wheels = _app_wheels(static_dist)
    wheel = wheels[0]
    assert _WHEEL_FILENAME_RE.match(wheel.name), f"Archive filename {wheel.name!r} does not match content-hash pattern"
    html_content = (static_dist / "index.html").read_text(encoding="utf-8")
    assert f"_webcompy-app-package/{wheel.name}" in html_content
    pyodide_cfg = _manifest(html_content)["pyodide"]
    assert "packages" not in pyodide_cfg
    assert pyodide_cfg["files"] == {f"/_webcompy-app-package/{wheel.name}": "./"}


@pytest.mark.spec("TEST-WHEEL-001")
def test_wheel_is_valid_zip(static_dist: pathlib.Path) -> None:
    assert zipfile.is_zipfile(_app_wheels(static_dist)[0])


@pytest.mark.spec("TEST-WHEEL-006")
def test_split_wheels_have_content_hashes_and_manifest_wiring(split_dist: pathlib.Path) -> None:
    wheels = _app_wheels(split_dist)
    assert len(wheels) == 2
    for wheel in wheels:
        assert _WHEEL_FILENAME_RE.match(wheel.name), f"Archive {wheel.name!r} does not match content-hash pattern"
        assert zipfile.is_zipfile(wheel), f"Not a valid zip: {wheel.name}"
    app_wheel = next((w for w in wheels if w.name.startswith("my_app")), wheels[-1])
    framework_wheel = next((w for w in wheels if w.name.startswith("webcompy-")), wheels[0])
    html_content = (split_dist / "index.html").read_text(encoding="utf-8")
    assert f"_webcompy-app-package/{framework_wheel.name}" in html_content
    assert f"_webcompy-app-package/{app_wheel.name}" in html_content
    fw_url = f"_webcompy-app-package/{framework_wheel.name}"
    app_url = f"_webcompy-app-package/{app_wheel.name}"
    assert html_content.index(fw_url) < html_content.index(app_url)
    pyodide_cfg = _manifest(html_content)["pyodide"]
    assert "packages" not in pyodide_cfg
    assert pyodide_cfg["files"] == {
        f"/{fw_url}": "./_wc_fw",
        f"/{app_url}": "./_wc_app",
    }


@pytest.mark.spec("TEST-TSRT-002")
def test_static_generation_emits_hashed_runtime_bundles(static_dist: pathlib.Path) -> None:
    runtime_dir = (
        pathlib.Path(__file__).resolve().parents[3]
        / "packages"
        / "webcompy-server"
        / "src"
        / "webcompy_server"
        / "_runtime"
    )
    manifest = json.loads((runtime_dir / "manifest.json").read_text(encoding="utf-8"))
    emitted_dir = static_dist / "_webcompy-runtime"
    assert emitted_dir.is_dir()
    for logical, hashed in manifest.items():
        assert (emitted_dir / hashed).read_bytes() == (runtime_dir / logical).read_bytes()


@pytest.mark.spec("TEST-HYDRATE-003")
def test_transfer_payload_shape(static_dist: pathlib.Path) -> None:
    html_content = (static_dist / "index.html").read_text(encoding="utf-8")
    match = _TRANSFER_RE.search(html_content)
    assert match is not None
    payload = json.loads(html_module.unescape(match.group(1)))
    assert payload["__webcompy_transfer_version__"] == 3
    assert isinstance(payload["signals"], dict)
    assert isinstance(payload["resources"], dict)
