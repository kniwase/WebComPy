from __future__ import annotations

import hashlib
import importlib
import sys
from pathlib import Path
from types import MappingProxyType, ModuleType

import httpx
import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.elements import raw as html
from webcompy_cli._build import resolve_build_artifacts
from webcompy_cli._output import materialize_build_assets
from webcompy_cli._pwa import precache_entries_for_artifacts
from webcompy_cli._server import create_asgi_app
from webcompy_cli.config._build_config import WebComPyBuildConfig
from webcompy_cli.config._pwa_config import ManifestConfig
from webcompy_server._runtime_assets import (
    RUNTIME_CACHE_CONTROL,
    RUNTIME_URL_PREFIX,
    load_runtime_manifest,
    read_runtime_file,
    runtime_asset_url,
    runtime_file_names,
)


@define_component()
def SampleView(_ctx):
    return html.DIV({}, "hello")


def _make_sample_app(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    base_url: str = "/",
    pkg_name: str,
) -> tuple[WebComPyApp, ModuleType, Path]:
    app_dir = tmp_path / pkg_name
    app_dir.mkdir(parents=True, exist_ok=True)
    (app_dir / "static").mkdir(exist_ok=True)
    (app_dir / "__init__.py").write_text("", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop(pkg_name, None)
    mod = importlib.import_module(pkg_name)
    app = WebComPyApp(
        root_component=SampleView,
        config=WebComPyAppConfig(base_url=base_url),
    )
    mod.app = app  # type: ignore[attr-defined]
    return app, mod, app_dir


def test_runtime_manifest_and_bundle_hashes() -> None:
    manifest = load_runtime_manifest()
    assert isinstance(manifest, MappingProxyType)
    assert set(manifest.keys()) == {"main.js", "pre-paint.js", "worker-entry.js"}
    assert runtime_file_names() == tuple(sorted(manifest.values()))

    for logical, hashed in manifest.items():
        data = read_runtime_file(hashed)
        digest = hashlib.sha256(data).hexdigest()[:8]
        stem = logical.removesuffix(".js")
        assert hashed == f"{stem}.{digest}.js"
        assert len(data) > 0

    with pytest.raises(KeyError):
        read_runtime_file("main.00000000.js")


def test_runtime_asset_url_normalization() -> None:
    manifest = load_runtime_manifest()
    main_hashed = manifest["main.js"]
    assert runtime_asset_url("/", "main.js") == f"/{RUNTIME_URL_PREFIX}/{main_hashed}"
    assert runtime_asset_url("/docs/", "main.js") == f"/docs/{RUNTIME_URL_PREFIX}/{main_hashed}"
    assert runtime_asset_url("/docs", "main.js") == f"/docs/{RUNTIME_URL_PREFIX}/{main_hashed}"
    with pytest.raises(KeyError):
        runtime_asset_url("/", "missing.js")


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["dev", "prod"])
async def test_dev_and_prod_server_serve_runtime_assets_immutable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
) -> None:
    app, mod, _app_dir = _make_sample_app(tmp_path, monkeypatch, base_url="/sub/", pkg_name=f"rt_srv_{mode}")
    build_config = WebComPyBuildConfig(mod, dependencies=[], serve_all_deps=False)
    serving = create_asgi_app(app, build_config, mode=mode)  # type: ignore[arg-type]
    manifest = load_runtime_manifest()
    hashed = manifest["pre-paint.js"]

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=serving.asgi),
        base_url="http://testserver",
    ) as client:
        r_prefixed = await client.get(f"/sub/{RUNTIME_URL_PREFIX}/{hashed}")
        r_plain = await client.get(f"/{RUNTIME_URL_PREFIX}/{hashed}")
        r_missing = await client.get(f"/sub/{RUNTIME_URL_PREFIX}/pre-paint.00000000.js")

    expected_bytes = read_runtime_file(hashed)
    for resp in (r_prefixed, r_plain):
        assert resp.status_code == 200
        assert resp.content == expected_bytes
        assert resp.headers["cache-control"] == RUNTIME_CACHE_CONTROL
        assert resp.headers["content-type"].startswith("text/javascript")
    assert r_missing.status_code == 404


def test_ssg_materialize_writes_runtime_bundles_and_pwa_precaches_them(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app, mod, app_dir = _make_sample_app(tmp_path, monkeypatch, pkg_name="rt_ssg_app")
    build_config = WebComPyBuildConfig(mod, dependencies=[], serve_all_deps=False)
    build_config.pwa.enabled = True
    build_config.pwa.manifest = ManifestConfig(name="Test")
    artifacts = resolve_build_artifacts(app, build_config, dev_mode=False)
    out_dir = tmp_path / "dist"
    out_dir.mkdir()
    materialize_build_assets(artifacts, app_dir, out_dir)

    manifest = load_runtime_manifest()
    for _logical, hashed in manifest.items():
        emitted = out_dir / RUNTIME_URL_PREFIX / hashed
        assert emitted.is_file()
        assert emitted.read_bytes() == read_runtime_file(hashed)

    entries = precache_entries_for_artifacts(build_config.pwa, artifacts, dist_dir=out_dir)
    for hashed in manifest.values():
        assert f"{RUNTIME_URL_PREFIX}/{hashed}" in entries
