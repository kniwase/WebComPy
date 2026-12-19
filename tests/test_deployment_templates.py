from __future__ import annotations

import importlib
import importlib.util
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from webcompy_cli._build import resolve_build_artifacts
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._secret_guard import scan_directory_for_secrets
from webcompy_data_server import ConnectionConfigError, load_connections_config

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = REPO_ROOT / "templates"

_TEMPLATE_CASES = [
    ("fastapi-aurora-pg", "sales_app", ()),
    ("cloudflare-d1-edge", "edge_app", ("edge-db",)),
    ("closed-network-spcs", "warehouse_app", ("arrow-calc",)),
]


def _import_isolated_template_config(template_copy: Path, app_pkg_name: str, monkeypatch: pytest.MonkeyPatch):
    for mod_name in list(sys.modules):
        if mod_name == app_pkg_name or mod_name.startswith(f"{app_pkg_name}."):
            del sys.modules[mod_name]
    monkeypatch.syspath_prepend(str(template_copy))
    importlib.invalidate_caches()
    cfg_mod = importlib.import_module(f"{app_pkg_name}.webcompy_config")
    return cfg_mod.config


def _fake_download_runtime_assets(
    pyodide_version: str,
    pyscript_version: str,
    modules_dir: Path,
    *,
    lock_file=None,
    include_micropython: bool = False,
) -> dict[str, tuple[Path, str]]:
    assets_root = modules_dir / "fake-runtime"
    assets_root.mkdir(parents=True, exist_ok=True)
    rel_paths = [
        "core.js",
        "core.css",
        "pyodide/pyodide.mjs",
        "pyodide/pyodide-lock.json",
    ]
    if include_micropython:
        rel_paths.extend(["micropython/micropython.mjs", "micropython/micropython.wasm"])
    out: dict[str, tuple[Path, str]] = {}
    for rel in rel_paths:
        target = assets_root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"stub-runtime-asset")
        out[rel] = (target, "0" * 64)
    return out


@pytest.mark.parametrize(("template_name", "app_pkg_name", "expected_workers"), _TEMPLATE_CASES)
def test_deployment_template_structure_and_zero_secrets_in_app_package(
    template_name: str,
    app_pkg_name: str,
    expected_workers: tuple[str, ...],
) -> None:
    root = TEMPLATES_DIR / template_name
    assert (root / "README.md").is_file()
    assert (root / "pyproject.toml").is_file()
    assert (root / "connections.toml.example").is_file()
    assert (root / "server.py").is_file()

    pkg_dir = root / app_pkg_name
    assert pkg_dir.is_dir()
    assert (pkg_dir / "app.py").is_file()
    assert (pkg_dir / "contracts.py").is_file()
    assert (pkg_dir / "webcompy_config.py").is_file()
    assert scan_directory_for_secrets(pkg_dir, label="app_package_path") == []


@pytest.mark.parametrize("runtime_mode", ["pyodide", "micropython-worker"])
@pytest.mark.parametrize(("template_name", "app_pkg_name", "expected_workers"), _TEMPLATE_CASES)
def test_deployment_template_builds_and_fails_closed_on_secrets_in_both_runtime_modes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    template_name: str,
    app_pkg_name: str,
    expected_workers: tuple[str, ...],
    runtime_mode: str,
) -> None:
    copy_dir = tmp_path / template_name
    shutil.copytree(TEMPLATES_DIR / template_name, copy_dir)

    build_config = _import_isolated_template_config(copy_dir, app_pkg_name, monkeypatch)
    build_config.runtime_mode = runtime_mode  # type: ignore[assignment]
    if template_name == "closed-network-spcs":
        assert build_config.standalone is True

    with (
        patch("webcompy_cli._build.resolve_lockfile", return_value=(None, [], [])),
        patch("webcompy_cli._build.download_runtime_assets", side_effect=_fake_download_runtime_assets),
    ):
        artifacts = resolve_build_artifacts(build_config.app, build_config)

    assert artifacts.runtime_mode == runtime_mode
    assert artifacts.app_package_files is not None
    assert artifacts.worker_script_map is not None
    assert "__webcompy_executor__" in artifacts.worker_script_map
    for worker_name in expected_workers:
        assert worker_name in artifacts.worker_script_map

    if runtime_mode == "micropython-worker":
        assert artifacts.mpy_wheel_filename is not None
        assert artifacts.app_worker_script is not None
        assert artifacts.mpy_wheel_filename in artifacts.app_package_files
    else:
        assert artifacts.mpy_wheel_filename is None
        assert artifacts.app_worker_script is None

    # Inject a synthetic connections.toml and .p8 private key into browser package -> must fail closed
    pkg_copy = copy_dir / app_pkg_name
    (pkg_copy / "connections.toml").write_text("[connections.db]\ntype = 'sqlite'\n", encoding="utf-8")
    (pkg_copy / "rsa_key.p8").write_text("-----BEGIN PRIVATE KEY-----\n", encoding="utf-8")

    violations = scan_directory_for_secrets(pkg_copy, label="app_package_path")
    assert any("connections.toml" in v for v in violations)
    assert any("rsa_key.p8" in v for v in violations)

    with (
        patch("webcompy_cli._build.resolve_lockfile", return_value=(None, [], [])),
        patch("webcompy_cli._build.download_runtime_assets", side_effect=_fake_download_runtime_assets),
        pytest.raises(WebComPyCliException, match=r"connections\.toml"),
    ):
        resolve_build_artifacts(build_config.app, build_config)


@pytest.mark.parametrize(
    ("template_name", "conn_name", "expected_type"),
    [
        ("fastapi-aurora-pg", "aurora", "async_client"),
        ("cloudflare-d1-edge", "d1", "async_client"),
        ("closed-network-spcs", "snowflake", "dbapi"),
    ],
)
def test_deployment_template_connections_toml_examples_validate(
    template_name: str,
    conn_name: str,
    expected_type: str,
) -> None:
    root = TEMPLATES_DIR / template_name
    cfg = load_connections_config(
        file_path=root / "connections.toml.example",
        base_dir=root,
        load_env=False,
    )
    assert conn_name in cfg.connections
    assert cfg.connections[conn_name].type == expected_type


def test_fastapi_template_registers_rpc_via_add_route_not_mount() -> None:
    server_src = (TEMPLATES_DIR / "fastapi-aurora-pg" / "server.py").read_text(encoding="utf-8")
    assert "host.add_route(" in server_src
    assert "host.mount(webcompy_app.rpc.path" not in server_src


def test_cloudflare_d1_template_fails_closed_when_token_file_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    copy_dir = tmp_path / "cloudflare-d1-edge"
    shutil.copytree(TEMPLATES_DIR / "cloudflare-d1-edge", copy_dir)
    (copy_dir / "edge_app" / "static").mkdir(exist_ok=True)

    for mod_name in list(sys.modules):
        if mod_name == "edge_app" or mod_name.startswith("edge_app."):
            del sys.modules[mod_name]
    monkeypatch.syspath_prepend(str(copy_dir))
    importlib.invalidate_caches()

    spec = importlib.util.spec_from_file_location("d1_template_server_test", copy_dir / "server.py")
    assert spec is not None and spec.loader is not None
    server_mod = importlib.util.module_from_spec(spec)
    with (
        patch("webcompy_cli._build.resolve_lockfile", return_value=(None, [], [])),
        patch("webcompy_cli._build.download_runtime_assets", side_effect=_fake_download_runtime_assets),
    ):
        spec.loader.exec_module(server_mod)

    missing_token = tmp_path / "nonexistent-d1-token"
    monkeypatch.setenv("D1_PROXY_URL", "https://d1-proxy.example.workers.dev")
    monkeypatch.setenv("D1_PROXY_TOKEN_FILE", str(missing_token))
    monkeypatch.setenv("D1_PROXY_TOKEN", "should-never-fallback")

    with pytest.raises(ConnectionConfigError, match="Secret file not found"):
        server_mod._open_d1_client()

    valid_token = tmp_path / "d1-token"
    valid_token.write_text("file-token-secret\n", encoding="utf-8")
    valid_token.chmod(0o600)
    monkeypatch.setenv("D1_PROXY_TOKEN_FILE", str(valid_token))

    import asyncio

    client = server_mod._open_d1_client()
    try:
        assert client.headers["authorization"] == "Bearer file-token-secret"
    finally:
        asyncio.run(client.aclose())
