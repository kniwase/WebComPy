# browser-dualrun: skip
"""Invariant tests for the four-package workspace topology and layer boundaries."""

from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PACKAGES_DIR = REPO_ROOT / "packages"
VERSION_MODULE = PACKAGES_DIR / "webcompy" / "src" / "webcompy" / "_version.py"
EXPECTED_PACKAGES = frozenset({"webcompy", "webcompy-server", "webcompy-cli", "webcompy-testing"})


def _load_toml(path: Path) -> dict[str, object]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _read_version() -> str:
    text = VERSION_MODULE.read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith('__version__ = "') and line.endswith('"'):
            return line.split('"', 2)[1]
    raise AssertionError(f"Could not read __version__ from {VERSION_MODULE}")


@pytest.mark.spec("INV-PKGTOP-001")
def test_workspace_contains_exact_four_published_packages() -> None:
    package_dirs = {p.name for p in PACKAGES_DIR.iterdir() if p.is_dir() and (p / "pyproject.toml").is_file()}
    assert package_dirs == EXPECTED_PACKAGES

    root_data = _load_toml(REPO_ROOT / "pyproject.toml")
    tool = root_data.get("tool")
    assert isinstance(tool, dict)
    uv = tool.get("uv")
    assert isinstance(uv, dict)
    sources = uv.get("sources")
    assert isinstance(sources, dict)
    assert set(sources.keys()) == EXPECTED_PACKAGES

    for pkg_name in EXPECTED_PACKAGES:
        pkg_dir = PACKAGES_DIR / pkg_name
        data = _load_toml(pkg_dir / "pyproject.toml")
        project = data.get("project")
        assert isinstance(project, dict)
        assert project.get("requires-python") == ">=3.12"
        src_dir = pkg_dir / "src" / pkg_name.replace("-", "_")
        assert src_dir.is_dir()


@pytest.mark.spec("INV-PKGTOP-002")
def test_core_package_including_data_has_zero_external_dependencies() -> None:
    data = _load_toml(PACKAGES_DIR / "webcompy" / "pyproject.toml")
    project = data.get("project")
    assert isinstance(project, dict)
    assert not project.get("dependencies")
    assert (PACKAGES_DIR / "webcompy" / "src" / "webcompy" / "data" / "__init__.py").is_file()

    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import json, sys, webcompy.data\n"
                "print(json.dumps({'sqlite3': 'sqlite3' in sys.modules, 'pyarrow': 'pyarrow' in sys.modules}))"
            ),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout.strip()) == {"sqlite3": False, "pyarrow": False}


@pytest.mark.spec("INV-PKGTOP-003")
def test_server_package_contains_data_and_optional_arrow_extra() -> None:
    data = _load_toml(PACKAGES_DIR / "webcompy-server" / "pyproject.toml")
    project = data.get("project")
    assert isinstance(project, dict)
    deps = project.get("dependencies")
    assert isinstance(deps, list)
    dep_names = {str(item).split("==", 1)[0].split(">=", 1)[0].strip().lower() for item in deps}
    assert {"webcompy", "httpx", "starlette", "nest-asyncio2"}.issubset(dep_names)
    assert "pyarrow" not in dep_names
    assert "uvicorn" not in dep_names
    assert "playwright" not in dep_names

    opt_deps = project.get("optional-dependencies")
    assert isinstance(opt_deps, dict)
    assert opt_deps.get("arrow") == ["pyarrow>=17.0"]
    assert (PACKAGES_DIR / "webcompy-server" / "src" / "webcompy_server" / "data" / "__init__.py").is_file()


@pytest.mark.spec("INV-PKGTOP-006")
def test_packages_preserve_distinct_public_api_boundaries() -> None:
    import webcompy
    from webcompy_server import ports as server_ports

    assert "data" in webcompy.__all__
    assert "ui" in webcompy.__all__
    for forbidden in (
        "WebComPyBuildConfig",
        "create_asgi_app",
        "TestRenderer",
        "ServerDOMPort",
        "DataServerPlugin",
        "DBAPIConnection",
    ):
        assert not hasattr(webcompy, forbidden)

    assert hasattr(server_ports, "VirtualDOMNode")
    assert hasattr(server_ports, "VirtualDOMEvent")


@pytest.mark.spec("INV-PKGTOP-010")
def test_core_optional_extras_cover_satellites_arrow_and_all() -> None:
    version = _read_version()
    data = _load_toml(PACKAGES_DIR / "webcompy" / "pyproject.toml")
    project = data.get("project")
    assert isinstance(project, dict)
    opt_deps = project.get("optional-dependencies")
    assert isinstance(opt_deps, dict)
    assert set(opt_deps.keys()) == {"server", "cli", "testing", "arrow", "all"}
    assert opt_deps["server"] == [f"webcompy-server=={version}"]
    assert opt_deps["cli"] == [f"webcompy-cli=={version}"]
    assert opt_deps["testing"] == [f"webcompy-testing=={version}"]
    assert opt_deps["arrow"] == [f"webcompy-server[arrow]=={version}"]
    assert set(opt_deps["all"]) == {
        f"webcompy-server[arrow]=={version}",
        f"webcompy-cli=={version}",
        f"webcompy-testing=={version}",
    }
