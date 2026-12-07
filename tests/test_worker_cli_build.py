"""Tests for CLI worker bootstrap generation, dev/prod serving, SSG output, and PWA precaching."""

from __future__ import annotations

import ast
import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path
from typing import Any

import pytest
from starlette.testclient import TestClient

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.elements import html
from webcompy.exception import WebComPyException
from webcompy.worker import WebWorker
from webcompy_cli import generate_static_site
from webcompy_cli._build import resolve_build_artifacts
from webcompy_cli._pyodide_lock import get_pyodide_version
from webcompy_cli._server import create_asgi_app
from webcompy_cli._workers import generate_worker_bootstrap_source, resolve_worker_scripts
from webcompy_cli.config import ManifestConfig, PWAConfig, WebComPyBuildConfig
from webcompy_server._html import PYSCRIPT_VERSION, _split_zip_import_paths


def _make_worker_project(
    tmp_path: Path,
    *,
    pkg_name: str = "worker_pkg",
    base_url: str = "/",
    wheel_mode: str = "bundled",
    worker_source: str | None = None,
    workers: list[WebWorker] | None = None,
    pwa: PWAConfig | None = None,
) -> tuple[Path, WebComPyApp, WebComPyBuildConfig]:
    pkg_dir = tmp_path / pkg_name
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "static").mkdir(exist_ok=True)

    lock_cache = (
        pkg_dir / ".webcompy_modules" / "pyodide-lock" / f"pyodide-lock-{get_pyodide_version(PYSCRIPT_VERSION)}.json"
    )
    lock_cache.parent.mkdir(parents=True, exist_ok=True)
    lock_cache.write_text(json.dumps({"packages": {}}), encoding="utf-8")

    if worker_source is not None:
        (pkg_dir / "workers.py").write_text(worker_source, encoding="utf-8")

    @define_component()
    def WorkerRoot(_ctx: Any):
        return html.DIV({"id": "root"}, "worker-app")

    app = WebComPyApp(
        root_component=WorkerRoot,
        config=WebComPyAppConfig(base_url=base_url),
    )
    for worker in workers or ():
        app.workers.register(worker)

    mod_path = pkg_dir / "app.py"
    mod_path.write_text("# test app module\n", encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"{pkg_name}_{tmp_path.name}", mod_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.app = app  # type: ignore[attr-defined]

    config = WebComPyBuildConfig(
        mod,
        dependencies=[],
        wheel_mode=wheel_mode,  # type: ignore[arg-type]
        pwa=pwa or PWAConfig(),
    )
    return pkg_dir, app, config


class TestWorkerBootstrapCodegen:
    def test_entrypoint_generates_deterministic_bootstrap_and_avoids_cpython_import(self, tmp_path: Path) -> None:
        worker_source = "import js\nraise AssertionError('must not execute on CPython during CLI build')\n"
        worker = WebWorker("Math Worker!", entrypoint="worker_pkg.workers:worker")
        _pkg_dir, app, config = _make_worker_project(
            tmp_path,
            worker_source=worker_source,
            workers=[worker],
        )

        artifacts_a = resolve_build_artifacts(app, config)
        artifacts_b = resolve_build_artifacts(app, config)

        assert artifacts_a.worker_script_map is not None
        assert artifacts_a.worker_script_files is not None
        assert artifacts_a.worker_script_map == artifacts_b.worker_script_map
        filename = artifacts_a.worker_script_map["Math Worker!"]
        assert filename.startswith("math-worker-")
        assert filename.endswith(".py")
        assert len(filename.removesuffix(".py").rsplit("-", 1)[1]) == 8

        payload, media_type = artifacts_a.worker_script_files[filename]
        assert media_type == "text/x-python; charset=utf-8"
        source = payload.decode("utf-8")
        ast.parse(source)
        assert "worker_pkg.workers" in source
        assert "run_worker(_target)" in source
        assert 'if "." not in sys.path:' in source
        assert 'sys.path.insert(0, ".")' in source

    def test_split_zip_mode_matches_html_import_paths(self, tmp_path: Path) -> None:
        worker = WebWorker("calc", entrypoint="worker_pkg.workers:holder.worker")
        _pkg_dir, app, config = _make_worker_project(
            tmp_path,
            wheel_mode="split",
            worker_source="# browser-only\n",
            workers=[worker],
        )

        artifacts = resolve_build_artifacts(app, config)
        assert artifacts.extra_wheel_filenames is not None
        assert artifacts.worker_script_map is not None
        assert artifacts.worker_script_files is not None

        filename = artifacts.worker_script_map["calc"]
        source = artifacts.worker_script_files[filename][0].decode("utf-8")
        expected_paths = _split_zip_import_paths(artifacts.extra_wheel_filenames)
        assert f"sys.path[:0] = {json.dumps(expected_paths)}" in source
        assert "('holder', 'worker')" in source

    def test_wheel_mode_omits_zip_sys_path_bootstrap(self) -> None:
        source = generate_worker_bootstrap_source(
            "worker_pkg.workers",
            "worker",
            use_files_zip=False,
            extra_wheel_filenames=["webcompy-0.1.0-py3-none-any.whl"],
        )
        ast.parse(source)
        assert "sys.path" not in source
        assert "run_worker(_target)" in source

    def test_generated_bootstrap_executes_and_validates_target_type(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        runs: list[WebWorker] = []
        target_worker = WebWorker("calc", entrypoint="fake_worker_mod:holder.worker")
        fake_mod = types.ModuleType("fake_worker_mod")
        fake_mod.holder = types.SimpleNamespace(worker=target_worker)  # type: ignore[attr-defined]
        fake_mod.not_a_worker = 123  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "fake_worker_mod", fake_mod)
        monkeypatch.setattr("webcompy.worker._runtime.run_worker", runs.append)

        ok_source = generate_worker_bootstrap_source("fake_worker_mod", "holder.worker", use_files_zip=False)
        exec(compile(ok_source, "<test-ok>", "exec"), {})
        assert runs == [target_worker]

        bad_source = generate_worker_bootstrap_source("fake_worker_mod", "not_a_worker", use_files_zip=False)
        with pytest.raises(TypeError, match="expected WebWorker"):
            exec(compile(bad_source, "<test-bad>", "exec"), {})

    def test_explicit_script_skips_codegen_and_takes_precedence(self, tmp_path: Path) -> None:
        explicit = WebWorker("explicit", script="/static/custom_worker.py")
        bundled = WebWorker("bundled", entrypoint="worker_pkg.workers:worker")
        pkg_dir, app, config = _make_worker_project(
            tmp_path,
            worker_source="# bundled\n",
            workers=[explicit, bundled],
        )

        artifacts = resolve_build_artifacts(app, config)
        assert artifacts.worker_script_map is not None
        assert set(artifacts.worker_script_map.keys()) == {"bundled"}
        assert "explicit" not in artifacts.worker_script_map

        app_only_explicit = WebComPyApp(
            root_component=app._root_component_def,
            config=WebComPyAppConfig(),
        )
        app_only_explicit.workers.register(WebWorker("explicit", script="/custom.py"))
        files, script_map = resolve_worker_scripts(
            app_only_explicit,
            app_package_path=pkg_dir,
            use_files_zip=True,
        )
        assert files is None
        assert script_map is None

    def test_missing_script_and_entrypoint_raises(self, tmp_path: Path) -> None:
        bad_worker = WebWorker("broken")
        _pkg_dir, app, config = _make_worker_project(tmp_path, workers=[bad_worker])
        with pytest.raises(WebComPyException, match="broken"):
            resolve_build_artifacts(app, config)

    @pytest.mark.parametrize(
        "entrypoint",
        [
            "worker_pkg.workers",
            "worker_pkg:workers:worker",
            ":worker",
            "worker_pkg:",
            "worker_pkg.workers:w;import os",
            "worker_pkg..workers:worker",
            ".worker_pkg:worker",
            "worker_pkg.class:worker",
        ],
    )
    def test_invalid_entrypoint_syntax_raises(self, tmp_path: Path, entrypoint: str) -> None:
        worker = WebWorker("bad", entrypoint=entrypoint)
        _pkg_dir, app, config = _make_worker_project(
            tmp_path,
            worker_source="# ok\n",
            workers=[worker],
        )
        with pytest.raises(WebComPyException, match="entrypoint"):
            resolve_build_artifacts(app, config)

    def test_missing_entrypoint_source_file_raises_and_init_package_passes(self, tmp_path: Path) -> None:
        missing_worker = WebWorker("missing", entrypoint="worker_pkg.missing:worker")
        _pkg_dir, app_missing, config_missing = _make_worker_project(
            tmp_path,
            worker_source="# exists\n",
            workers=[missing_worker],
        )
        with pytest.raises(WebComPyException, match=r"worker_pkg\.missing"):
            resolve_build_artifacts(app_missing, config_missing)

        pkg_init_worker = WebWorker("rootmod", entrypoint="worker_pkg:worker")
        _pkg_dir2, app_init, config_init = _make_worker_project(
            tmp_path,
            workers=[pkg_init_worker],
        )
        artifacts = resolve_build_artifacts(app_init, config_init)
        assert artifacts.worker_script_map is not None
        assert "rootmod" in artifacts.worker_script_map

    def test_zero_worker_app_keeps_registry_none_and_avoids_importing_worker_module(self, tmp_path: Path) -> None:
        pkg_dir, app, config = _make_worker_project(tmp_path, workers=None)
        assert app._worker_registry is None

        artifacts = resolve_build_artifacts(app, config)
        assert app._worker_registry is None
        assert artifacts.worker_script_files is None
        assert artifacts.worker_script_map is None

        code = (
            "import sys, importlib.util\n"
            "from pathlib import Path\n"
            "from webcompy.app import WebComPyApp\n"
            "from webcompy.components import define_component\n"
            "from webcompy.elements import html\n"
            "from webcompy_cli._build import resolve_build_artifacts\n"
            "from webcompy_cli.config import WebComPyBuildConfig\n"
            "assert 'webcompy.worker' not in sys.modules\n"
            f"pkg = Path({str(pkg_dir)!r})\n"
            "spec = importlib.util.spec_from_file_location('lazy_app', pkg / 'app.py')\n"
            "mod = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(mod)\n"
            "@define_component()\n"
            "def WorkerRoot(_ctx):\n"
            "    return html.DIV({}, 'hi')\n"
            "mod.app = WebComPyApp(root_component=WorkerRoot)\n"
            "cfg = WebComPyBuildConfig(mod, dependencies=[])\n"
            "artifacts = resolve_build_artifacts(mod.app, cfg)\n"
            "assert mod.app._worker_registry is None\n"
            "assert artifacts.worker_script_files is None\n"
            "assert 'webcompy.worker' not in sys.modules\n"
        )
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr


class TestWorkerServingAndSSG:
    @pytest.mark.parametrize("mode", ["dev", "prod"])
    def test_create_asgi_app_serves_worker_scripts_and_headers(self, tmp_path: Path, mode: str) -> None:
        worker = WebWorker("math", entrypoint="worker_pkg.workers:worker")
        _pkg_dir, app, config = _make_worker_project(
            tmp_path,
            base_url="/app/",
            worker_source="# worker\n",
            workers=[worker],
        )

        serving = create_asgi_app(app, config, mode=mode)  # type: ignore[arg-type]
        assert serving.artifacts is not None
        assert serving.artifacts.worker_script_map is not None
        assert serving.artifacts.worker_script_files is not None
        filename = serving.artifacts.worker_script_map["math"]
        expected_bytes = serving.artifacts.worker_script_files[filename][0]
        expected_cc = "no-cache" if mode == "dev" else "public, max-age=31536000, immutable"

        client = TestClient(serving.asgi)
        for url in (f"/_webcompy-worker/{filename}", f"/app/_webcompy-worker/{filename}"):
            resp = client.get(url)
            assert resp.status_code == 200
            assert resp.headers["content-type"].lower() == "text/x-python; charset=utf-8"
            assert resp.headers["cache-control"] == expected_cc
            assert resp.content == expected_bytes

        missing = client.get("/app/_webcompy-worker/nonexistent.py")
        assert missing.status_code == 404

    @pytest.mark.asyncio
    async def test_ssg_materializes_worker_scripts_and_includes_in_pwa_precache(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        worker = WebWorker("math", entrypoint="worker_pkg.workers:worker")
        pkg_dir, app, config = _make_worker_project(
            tmp_path / "with_workers",
            worker_source="# ssg worker\n",
            workers=[worker],
            pwa=PWAConfig(enabled=True, manifest=ManifestConfig(name="W", short_name="W")),
        )
        artifacts = resolve_build_artifacts(app, config)
        assert artifacts.worker_script_map is not None
        assert artifacts.worker_script_files is not None
        filename = artifacts.worker_script_map["math"]
        expected_bytes = artifacts.worker_script_files[filename][0]

        monkeypatch.setattr("webcompy_cli._generate.get_params", lambda: ("generate", {}))
        monkeypatch.setattr("webcompy_cli._generate.discover_config", lambda _cfg: config)

        await generate_static_site()

        dist_dir = pkg_dir / "dist"
        materialized = dist_dir / "_webcompy-worker" / filename
        assert materialized.is_file()
        assert materialized.read_bytes() == expected_bytes
        sw_text = (dist_dir / "sw.js").read_text(encoding="utf-8")
        assert f"_webcompy-worker/{filename}" in sw_text

    @pytest.mark.asyncio
    async def test_programmatic_generate_static_site_materializes_workers(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        worker = WebWorker("math", entrypoint="worker_pkg.workers:worker")
        pkg_dir, app, config = _make_worker_project(
            tmp_path / "prog_workers",
            worker_source="# programmatic worker\n",
            workers=[worker],
        )
        monkeypatch.setitem(sys.modules, f"{config.app_module.__name__}", config.app_module)
        monkeypatch.setattr("webcompy_cli._generate.get_params", lambda: ("generate", {}))
        monkeypatch.setattr(
            "webcompy_cli._lockfile_sync.resolve_dependencies", lambda cfg: setattr(cfg, "dependencies", [])
        )

        (pkg_dir / "pyproject.toml").write_text(
            '[project]\nname = "worker-pkg"\nversion = "0.1.0"\ndependencies = []\n', encoding="utf-8"
        )

        await generate_static_site(app)

        worker_dir = pkg_dir / "dist" / "_webcompy-worker"
        assert worker_dir.is_dir()
        files = list(worker_dir.glob("math-*.py"))
        assert len(files) == 1
        assert "worker_pkg.workers" in files[0].read_text(encoding="utf-8")

    @pytest.mark.asyncio
    async def test_ssg_omits_worker_directory_when_no_generated_workers(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        pkg_dir, _app, config = _make_worker_project(tmp_path / "no_workers", workers=None)
        monkeypatch.setattr("webcompy_cli._generate.get_params", lambda: ("generate", {}))
        monkeypatch.setattr("webcompy_cli._generate.discover_config", lambda _cfg: config)

        await generate_static_site()

        dist_dir = pkg_dir / "dist"
        assert dist_dir.is_dir()
        assert not (dist_dir / "_webcompy-worker").exists()


class TestWorkerHtmlMetadata:
    def test_generate_html_emits_worker_meta_only_when_non_empty(self) -> None:
        from bs4 import BeautifulSoup

        from webcompy_testing import create_test_app, render_app_html

        @define_component()
        def MetaRoot(_ctx: Any):
            return html.DIV({}, "meta-root")

        app_default = create_test_app(root_component=MetaRoot, base_url="/")
        html_without = render_app_html(
            app_default,
            app_package_name="meta_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="meta_pkg.zip",
        )
        assert 'name="webcompy-workers"' not in html_without

        html_empty = render_app_html(
            app_default,
            app_package_name="meta_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="meta_pkg.zip",
            worker_scripts={},
        )
        assert 'name="webcompy-workers"' not in html_empty

        app_sub = create_test_app(root_component=MetaRoot, base_url="/sub/")
        html_with = render_app_html(
            app_sub,
            app_package_name="meta_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="meta_pkg.zip",
            worker_scripts={"zeta": "zeta-bbbb2222.py", "math": "math-aaaa1111.py"},
        )
        soup = BeautifulSoup(html_with, "html.parser")
        head = soup.find("head")
        assert head is not None
        meta = head.find("meta", attrs={"name": "webcompy-workers"})
        assert meta is not None
        assert json.loads(str(meta.get("content", ""))) == {
            "math": "/sub/_webcompy-worker/math-aaaa1111.py",
            "zeta": "/sub/_webcompy-worker/zeta-bbbb2222.py",
        }

    def test_create_asgi_app_forwards_worker_script_map_to_html(self, tmp_path: Path) -> None:
        from bs4 import BeautifulSoup

        worker = WebWorker("math", entrypoint="worker_pkg.workers:worker")
        _pkg_dir, app, config = _make_worker_project(
            tmp_path,
            base_url="/sub/",
            worker_source="# worker\n",
            workers=[worker],
        )

        serving = create_asgi_app(app, config, mode="prod")
        assert serving.artifacts is not None and serving.artifacts.worker_script_map is not None
        expected_filename = serving.artifacts.worker_script_map["math"]

        client = TestClient(serving.asgi)
        resp = client.get("/sub/")
        assert resp.status_code == 200
        soup = BeautifulSoup(resp.text, "html.parser")
        meta = soup.find("meta", attrs={"name": "webcompy-workers"})
        assert meta is not None
        assert json.loads(str(meta.get("content", ""))) == {
            "math": f"/sub/_webcompy-worker/{expected_filename}",
        }
