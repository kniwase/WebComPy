"""Tests for CLI worker bootstrap generation, dev/prod serving, SSG output, and PWA precaching."""

from __future__ import annotations

import ast
import importlib.util
import json
import subprocess
import sys
import types
import zipfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from starlette.testclient import TestClient

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.elements import raw as html
from webcompy.exception import WebComPyException
from webcompy.worker import WebWorker
from webcompy_cli import generate_static_site
from webcompy_cli._build import resolve_build_artifacts
from webcompy_cli._lockfile import (
    LOCKFILE_NAME,
    Lockfile,
    PurePythonPackageEntry,
    WasmPackageEntry,
    WorkerLockEntry,
)
from webcompy_cli._pyodide_lock import PYODIDE_LOCK_URL_TEMPLATE
from webcompy_cli._server import create_asgi_app
from webcompy_cli._workers import generate_worker_bootstrap_source, resolve_worker_scripts
from webcompy_cli.config import ManifestConfig, PWAConfig, WebComPyBuildConfig, WorkerBuildConfig
from webcompy_server._html import PYODIDE_VERSION, _split_zip_import_paths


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

    lock_cache = pkg_dir / ".webcompy_modules" / "pyodide-lock" / f"pyodide-lock-{PYODIDE_VERSION}.json"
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
        assert set(script_map.keys()) == set()
        assert "explicit" not in script_map
        assert files == {}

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
        assert not artifacts.worker_script_files
        assert not artifacts.worker_script_map

        code = (
            "import sys, importlib.util\n"
            "from pathlib import Path\n"
            "from webcompy.app import WebComPyApp\n"
            "from webcompy.components import define_component\n"
            "from webcompy.elements import raw as html\n"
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
            "assert not artifacts.worker_script_map\n"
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
    async def test_ssg_emits_only_builtin_executor_worker_when_no_user_workers(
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
        worker_dir = dist_dir / "_webcompy-worker"
        assert not worker_dir.exists() or list(worker_dir.glob("*.py")) == []
        index_html = (dist_dir / "index.html").read_text(encoding="utf-8")
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(index_html, "html.parser")
        manifest_el = soup.find("script", attrs={"id": "wc-manifest", "type": "application/json"})
        assert manifest_el is not None
        assert json.loads(manifest_el.string or "")["workers"]["entries"] == {
            "__webcompy_executor__": {"role": "executor"},
        }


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
        soup_wo = BeautifulSoup(html_without, "html.parser")
        m_wo = json.loads(soup_wo.find("script", attrs={"id": "wc-manifest"}).string or "")
        assert m_wo["workers"]["entries"] == {"__webcompy_executor__": {"role": "executor"}}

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
        assert soup.find("meta", attrs={"name": "webcompy-workers"}) is None
        manifest_el = soup.find("script", attrs={"id": "wc-manifest", "type": "application/json"})
        assert manifest_el is not None
        assert json.loads(manifest_el.string or "")["workers"]["entries"] == {
            "__webcompy_executor__": {"role": "executor"},
            "math": {"role": "compute", "script_url": "/sub/_webcompy-worker/math-aaaa1111.py"},
            "zeta": {"role": "compute", "script_url": "/sub/_webcompy-worker/zeta-bbbb2222.py"},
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
        assert soup.find("meta", attrs={"name": "webcompy-workers"}) is None
        manifest_el = soup.find("script", attrs={"id": "wc-manifest", "type": "application/json"})
        assert manifest_el is not None
        assert json.loads(manifest_el.string or "")["workers"]["entries"] == {
            "__webcompy_executor__": {"role": "executor"},
            "math": {"role": "compute", "script_url": f"/sub/_webcompy-worker/{expected_filename}"},
        }


def _create_fake_local_pkg(site_dir: Path, name: str, *, single_file: bool = False) -> None:
    site_dir.mkdir(parents=True, exist_ok=True)
    if single_file:
        (site_dir / f"{name}.py").write_text(f"PKG = {name!r}\n", encoding="utf-8")
    else:
        pkg = site_dir / name
        pkg.mkdir(parents=True, exist_ok=True)
        (pkg / "__init__.py").write_text(f"PKG = {name!r}\n", encoding="utf-8")
    dist_info = site_dir / f"{name}-1.0.0.dist-info"
    dist_info.mkdir(parents=True, exist_ok=True)
    (dist_info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0.0\n", encoding="utf-8")


class TestPerWorkerDependencyBuildIsolation:
    @pytest.mark.parametrize(
        ("use_files_zip", "extra_wheel_filenames"),
        [
            (True, None),
            (True, ["webcompy-0+sha.12345678.zip"]),
            (False, None),
        ],
    )
    def test_bootstrap_injects_worker_deps_sys_path_across_modes(
        self,
        use_files_zip: bool,
        extra_wheel_filenames: list[str] | None,
    ) -> None:
        with_deps = generate_worker_bootstrap_source(
            "worker_pkg.workers",
            "worker",
            use_files_zip=use_files_zip,
            extra_wheel_filenames=extra_wheel_filenames,
            has_worker_deps=True,
        )
        without_deps = generate_worker_bootstrap_source(
            "worker_pkg.workers",
            "worker",
            use_files_zip=use_files_zip,
            extra_wheel_filenames=extra_wheel_filenames,
            has_worker_deps=False,
        )
        ast.parse(with_deps)
        ast.parse(without_deps)
        assert "./_wc_worker_deps" in with_deps
        assert "./_wc_worker_deps" not in without_deps

    @pytest.mark.parametrize("wheel_mode", ["bundled", "split"])
    def test_resolve_build_artifacts_isolates_main_and_deduplicates_deps(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        wheel_mode: str,
    ) -> None:
        site_dir = tmp_path / "site_packages"
        _create_fake_local_pkg(site_dir, "shared_dep")
        _create_fake_local_pkg(site_dir, "worker_helper")
        _create_fake_local_pkg(site_dir, "solo_mod", single_file=True)
        _create_fake_local_pkg(site_dir, "other_mod", single_file=True)
        monkeypatch.syspath_prepend(str(site_dir))

        worker = WebWorker("chart", entrypoint="worker_pkg.workers:worker")
        pkg_dir, app, config = _make_worker_project(
            tmp_path,
            wheel_mode=wheel_mode,
            worker_source="# chart worker\n",
            workers=[worker],
        )
        config.dependencies = ["shared_dep"]
        config.workers = {"chart": WorkerBuildConfig(dependencies=["numpy", "shared_dep", "worker_helper", "solo_mod"])}

        pyodide_ver = PYODIDE_VERSION
        lockfile = Lockfile(
            pyodide_version=pyodide_ver,
            pure_python_packages={
                "shared_dep": PurePythonPackageEntry(version="1.0.0", source="explicit", in_pyodide_cdn=False),
            },
            workers={
                "chart": WorkerLockEntry(
                    wasm_packages={
                        "numpy": WasmPackageEntry(
                            version="2.0.0",
                            file_name="numpy-2.0.0-cp314-cp314-pyodide_2026_0_wasm32.whl",
                            sha256="a" * 64,
                            source="explicit",
                        ),
                    },
                    pure_python_packages={
                        "shared_dep": PurePythonPackageEntry(version="1.0.0", source="explicit", in_pyodide_cdn=False),
                        "worker_helper": PurePythonPackageEntry(
                            version="1.0.0", source="explicit", in_pyodide_cdn=False
                        ),
                        "solo_mod": PurePythonPackageEntry(version="1.0.0", source="explicit", in_pyodide_cdn=False),
                    },
                ),
            },
        )
        (pkg_dir / LOCKFILE_NAME).write_text(json.dumps(lockfile.to_dict()), encoding="utf-8")

        artifacts = resolve_build_artifacts(app, config)
        assert artifacts.pyodide_package_names == []
        assert artifacts.wheel_filename.endswith(".zip")
        assert artifacts.lockfile_url is None
        assert artifacts.worker_lockfile_url is None
        assert artifacts.worker_packages == {"chart": ["numpy"]}
        assert artifacts.worker_dep_archives is not None
        archive_name = artifacts.worker_dep_archives["chart"]
        assert archive_name.startswith("worker_chart_deps-0+sha.")
        assert archive_name.endswith(".zip")
        if wheel_mode == "split":
            assert artifacts.extra_wheel_filenames is not None
            assert archive_name not in artifacts.extra_wheel_filenames

        assert artifacts.app_package_files is not None and archive_name in artifacts.app_package_files
        archive_bytes, _ = artifacts.app_package_files[archive_name]
        with zipfile.ZipFile(io_bytes := __import__("io").BytesIO(archive_bytes)) as zf:
            _ = io_bytes
            names = set(zf.namelist())
            assert names == {"worker_helper/__init__.py", "solo_mod.py"}
            assert not any("shared_dep" in n for n in names)
            assert not any("other_mod" in n for n in names)

        assert artifacts.worker_script_map is not None and artifacts.worker_script_files is not None
        script_bytes, _ = artifacts.worker_script_files[artifacts.worker_script_map["chart"]]
        assert "./_wc_worker_deps" in script_bytes.decode("utf-8")

    def test_union_local_wasm_cdn_mirror_and_worker_config_warning(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        worker = WebWorker("chart", entrypoint="worker_pkg.workers:worker", config={"packages": ["pandas"]})
        pkg_dir, app, config = _make_worker_project(
            tmp_path,
            base_url="/sub/",
            worker_source="# chart worker\n",
            workers=[worker],
        )
        config.wasm_serving = "local"
        config.runtime_serving = "cdn"
        config.serve_all_deps = True
        config.workers = {"chart": WorkerBuildConfig(dependencies=["numpy", "six"])}

        pyodide_ver = PYODIDE_VERSION
        numpy_whl_name = "numpy-2.0.0-cp314-cp314-pyodide_2026_0_wasm32.whl"
        six_whl_name = "six-1.16.0-py2.py3-none-any.whl"
        fake_numpy_whl = tmp_path / numpy_whl_name
        fake_numpy_whl.write_bytes(b"fake-numpy-wheel")
        fake_six_whl = tmp_path / six_whl_name
        with zipfile.ZipFile(fake_six_whl, "w") as zf:
            zf.writestr("six.py", "__version__ = '1.16.0'\n")
            zf.writestr("six-1.16.0.dist-info/METADATA", "Name: six\nVersion: 1.16.0\n")
            zf.writestr("six-1.16.0.dist-info/top_level.txt", "six\n")

        lockfile = Lockfile(
            pyodide_version=pyodide_ver,
            workers={
                "chart": WorkerLockEntry(
                    wasm_packages={
                        "numpy": WasmPackageEntry(
                            version="2.0.0",
                            file_name=numpy_whl_name,
                            sha256="a" * 64,
                            source="explicit",
                        ),
                    },
                    pure_python_packages={
                        "six": PurePythonPackageEntry(
                            version="1.16.0",
                            source="explicit",
                            in_pyodide_cdn=True,
                            pyodide_file_name=six_whl_name,
                            pyodide_sha256="b" * 64,
                        ),
                    },
                ),
            },
        )
        (pkg_dir / LOCKFILE_NAME).write_text(json.dumps(lockfile.to_dict()), encoding="utf-8")

        with (
            patch("webcompy_cli._build.download_wasm_wheels", return_value={"numpy": fake_numpy_whl}),
            patch("webcompy_cli._build.download_pyodide_wheel", return_value=fake_six_whl) as mock_dl_py,
        ):
            artifacts = resolve_build_artifacts(app, config)

        err = capsys.readouterr().err
        assert "WebWorker 'chart' specifies 'packages' in WebWorker.config" in err
        assert mock_dl_py.called
        assert artifacts.pyodide_package_names == []
        assert artifacts.lockfile_url is None
        assert artifacts.worker_lockfile_url == PYODIDE_LOCK_URL_TEMPLATE.format(version=pyodide_ver)
        assert artifacts.wasm_local_urls == {"numpy": f"/sub/_webcompy-assets/packages/{numpy_whl_name}"}
        assert artifacts.wasm_asset_files == {numpy_whl_name: fake_numpy_whl}
        assert artifacts.worker_packages == {"chart": ["numpy"]}
        assert artifacts.worker_dep_archives is not None
        archive_name = artifacts.worker_dep_archives["chart"]
        assert artifacts.app_package_files is not None
        with zipfile.ZipFile(__import__("io").BytesIO(artifacts.app_package_files[archive_name][0])) as zf:
            assert "six.py" in zf.namelist()

        config.runtime_serving = "local"
        fake_runtime = tmp_path / "pyodide.mjs"
        fake_runtime.write_text("export default {};", encoding="utf-8")
        with (
            patch("webcompy_cli._build.download_wasm_wheels", return_value={"numpy": fake_numpy_whl}),
            patch("webcompy_cli._build.download_pyodide_wheel", return_value=fake_six_whl),
            patch(
                "webcompy_cli._build.download_runtime_assets",
                return_value={"pyodide/pyodide.mjs": (fake_runtime, "c" * 64)},
            ),
            patch("webcompy_cli._build.verify_and_update_runtime_assets"),
        ):
            artifacts_local_rt = resolve_build_artifacts(app, config)
        assert artifacts_local_rt.lockfile_url is None
        assert artifacts_local_rt.worker_lockfile_url is None

    def test_asgi_live_ssr_routes_under_base_url_subpath(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        site_dir = tmp_path / "site_packages"
        _create_fake_local_pkg(site_dir, "worker_helper")
        monkeypatch.syspath_prepend(str(site_dir))

        worker = WebWorker("chart", entrypoint="worker_pkg.workers:worker")
        pkg_dir, app, config = _make_worker_project(
            tmp_path,
            base_url="/sub/",
            worker_source="# worker\n",
            workers=[worker],
        )
        config.wasm_serving = "local"
        config.workers = {"chart": WorkerBuildConfig(dependencies=["numpy", "worker_helper"])}

        pyodide_ver = PYODIDE_VERSION
        numpy_whl_name = "numpy-2.0.0-cp314-cp314-pyodide_2026_0_wasm32.whl"
        fake_numpy_whl = tmp_path / numpy_whl_name
        fake_numpy_whl.write_bytes(b"fake-numpy-wheel")
        lockfile = Lockfile(
            pyodide_version=pyodide_ver,
            workers={
                "chart": WorkerLockEntry(
                    wasm_packages={
                        "numpy": WasmPackageEntry(
                            version="2.0.0",
                            file_name=numpy_whl_name,
                            sha256="a" * 64,
                            source="explicit",
                        ),
                    },
                    pure_python_packages={
                        "worker_helper": PurePythonPackageEntry(
                            version="1.0.0", source="explicit", in_pyodide_cdn=False
                        ),
                    },
                ),
            },
        )
        (pkg_dir / LOCKFILE_NAME).write_text(json.dumps(lockfile.to_dict()), encoding="utf-8")

        with patch("webcompy_cli._build.download_wasm_wheels", return_value={"numpy": fake_numpy_whl}):
            serving = create_asgi_app(app, config, mode="prod")

        assert serving.artifacts is not None
        assert serving.artifacts.worker_script_map is not None
        assert serving.artifacts.worker_dep_archives is not None
        script_name = serving.artifacts.worker_script_map["chart"]
        archive_name = serving.artifacts.worker_dep_archives["chart"]

        client = TestClient(serving.asgi)
        r_pkg = client.get(f"/sub/_webcompy-app-package/{archive_name}")
        assert r_pkg.status_code == 200
        r_script = client.get(f"/sub/_webcompy-worker/{script_name}")
        assert r_script.status_code == 200
        assert "./_wc_worker_deps" in r_script.text
        r_wasm = client.get(f"/sub/_webcompy-assets/packages/{numpy_whl_name}")
        assert r_wasm.status_code == 200


class TestExternalWorkerPackageBundlingAndAst:
    @pytest.mark.parametrize("wheel_mode", ["bundled", "split"])
    def test_zero_dependency_external_worker_bundles_archive_without_polluting_main(
        self,
        tmp_path: Path,
        wheel_mode: str,
    ) -> None:
        ext_root = tmp_path / "ext_calc_proj"
        (ext_root / "src" / "ext_calc").mkdir(parents=True)
        (ext_root / "src" / "ext_calc" / "__init__.py").write_text("", encoding="utf-8")
        (ext_root / "src" / "ext_calc" / "entry.py").write_text(
            "import browser_only_nonexistent_pkg\n"
            "from webcompy.worker import WebWorker\n\n"
            "worker = WebWorker('calc', entrypoint='ext_calc.entry:worker')\n\n"
            "@worker.rpc\n"
            "def add(a: int, b: int) -> int:\n"
            "    return a + b\n",
            encoding="utf-8",
        )
        (ext_root / "pyproject.toml").write_text(
            '[project]\nname = "ext-calc"\nversion = "0.1.0"\ndependencies = ["webcompy"]\n',
            encoding="utf-8",
        )

        worker = WebWorker("calc", entrypoint="ext_calc.entry:worker")
        _pkg_dir, app, config = _make_worker_project(
            tmp_path,
            wheel_mode=wheel_mode,
            workers=[worker],
        )
        config.workers = {"calc": WorkerBuildConfig(package_path="../ext_calc_proj")}

        # Ensure zero-dep external worker even when main app has empty dependencies and zero lockfile worker entries
        artifacts = resolve_build_artifacts(app, config)
        assert artifacts.pyodide_package_names == []
        assert artifacts.wheel_filename.endswith(".zip")
        assert artifacts.lockfile_url is None
        assert artifacts.worker_lockfile_url is None
        assert artifacts.worker_packages is None
        assert artifacts.worker_dep_archives is not None
        archive_name = artifacts.worker_dep_archives["calc"]
        assert archive_name.startswith("worker_calc_deps-0+sha.")
        assert archive_name.endswith(".zip")
        if wheel_mode == "split":
            assert artifacts.extra_wheel_filenames is not None
            assert archive_name not in artifacts.extra_wheel_filenames

        assert artifacts.app_package_files is not None
        assert archive_name in artifacts.app_package_files
        with zipfile.ZipFile(__import__("io").BytesIO(artifacts.app_package_files[archive_name][0])) as w_zf:
            w_names = set(w_zf.namelist())
            assert {"ext_calc/__init__.py", "ext_calc/entry.py"} == w_names

        with zipfile.ZipFile(
            __import__("io").BytesIO(artifacts.app_package_files[artifacts.wheel_filename][0])
        ) as m_zf:
            assert not any("ext_calc" in name for name in m_zf.namelist())

        assert artifacts.worker_script_map is not None and artifacts.worker_script_files is not None
        script_bytes, _ = artifacts.worker_script_files[artifacts.worker_script_map["calc"]]
        script_src = script_bytes.decode("utf-8")
        assert "./_wc_worker_deps" in script_src
        assert "importlib.import_module('ext_calc.entry')" in script_src

    def test_bundles_when_lockfile_is_none(self, tmp_path: Path) -> None:
        ext_dir = tmp_path / "pure_ext"
        ext_dir.mkdir()
        (ext_dir / "__init__.py").write_text("", encoding="utf-8")
        (ext_dir / "worker.py").write_text("worker = object()\n", encoding="utf-8")

        worker = WebWorker("calc", entrypoint="pure_ext.worker:worker")
        _pkg_dir, app, config = _make_worker_project(tmp_path, workers=[worker])
        config.workers = {"calc": WorkerBuildConfig(package_path="../pure_ext")}

        with patch("webcompy_cli._build.resolve_lockfile", return_value=(None, [], [])):
            artifacts = resolve_build_artifacts(app, config)

        assert artifacts.worker_dep_archives is not None
        archive_name = artifacts.worker_dep_archives["calc"]
        assert artifacts.app_package_files is not None
        with zipfile.ZipFile(__import__("io").BytesIO(artifacts.app_package_files[archive_name][0])) as zf:
            assert set(zf.namelist()) == {"pure_ext/__init__.py", "pure_ext/worker.py"}

    def test_static_ast_validation_recognizes_exports_and_rejects_bad_entrypoints(self, tmp_path: Path) -> None:
        @define_component()
        def AstCheckRoot(_ctx):
            return html.DIV({}, "ok")

        pkg_dir = tmp_path / "ast_ext"
        pkg_dir.mkdir()
        (pkg_dir / "__init__.py").write_text("", encoding="utf-8")

        def _run_resolve(source: str, entrypoint: str = "ast_ext.entry:worker") -> None:
            (pkg_dir / "entry.py").write_text(source, encoding="utf-8")
            app = WebComPyApp(root_component=AstCheckRoot)
            app.workers.register(WebWorker("calc", entrypoint=entrypoint))
            resolve_worker_scripts(
                app,
                app_package_path=tmp_path / "main_app",
                use_files_zip=True,
                worker_dep_archives={"calc": "worker_calc_deps-0+sha.12345678.zip"},
                worker_package_dirs={"calc": ("ast_ext", pkg_dir)},
            )

        # Valid patterns without CPython import
        _run_resolve("import nonexistent_pyodide_only\nworker = object()\n")
        _run_resolve("from .impl import worker\n")
        _run_resolve("from .impl import *\n")
        _run_resolve("def __getattr__(name: str):\n    return None\n")
        _run_resolve(
            "from typing import TYPE_CHECKING\nworker: object = object()\nif TYPE_CHECKING:\n    run_worker(worker)\n"
        )
        _run_resolve("worker = object()\nif __name__ == '__main__':\n    run_worker(worker)\n")
        _run_resolve("worker = object()\nif False:\n    run_worker(worker)\n")
        _run_resolve("def worker():\n    run_worker(worker)\n")
        _run_resolve("class Helper:\n    def start(self):\n        run_worker(worker)\nworker = Helper\n")
        (pkg_dir / "entry.py").write_bytes(b"# -*- coding: latin-1 -*-\n# cafe: \xe9\nworker = object()\n")
        app_pep263 = WebComPyApp(root_component=AstCheckRoot)
        app_pep263.workers.register(WebWorker("calc", entrypoint="ast_ext.entry:worker"))
        resolve_worker_scripts(
            app_pep263,
            app_package_path=tmp_path / "main_app",
            use_files_zip=True,
            worker_dep_archives={"calc": "worker_calc_deps-0+sha.12345678.zip"},
            worker_package_dirs={"calc": ("ast_ext", pkg_dir)},
        )

        # Reject missing package prefix match
        with pytest.raises(WebComPyException, match="must reference external package"):
            _run_resolve("worker = object()\n", entrypoint="other_pkg.entry:worker")

        # Reject syntax error & malformed encoding bytes
        with pytest.raises(WebComPyException, match="Syntax error"):
            _run_resolve("def broken(:\n")
        (pkg_dir / "entry.py").write_bytes(b"\xff\xfe\x00worker = object()\n")
        with pytest.raises(WebComPyException, match="Syntax error"):
            resolve_worker_scripts(
                app_pep263,
                app_package_path=tmp_path / "main_app",
                use_files_zip=True,
                worker_dep_archives={"calc": "worker_calc_deps-0+sha.12345678.zip"},
                worker_package_dirs={"calc": ("ast_ext", pkg_dir)},
            )

        # Reject missing attribute / annotation-only attribute / exempt-guard-only attribute
        with pytest.raises(WebComPyException, match="does not define or export attribute 'worker'"):
            _run_resolve("other_var = 1\n")
        with pytest.raises(WebComPyException, match="does not define or export attribute 'worker'"):
            _run_resolve("worker: object\n")
        with pytest.raises(WebComPyException, match="does not define or export attribute 'worker'"):
            _run_resolve("from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    worker = object()\n")
        with pytest.raises(WebComPyException, match="does not define or export attribute 'worker'"):
            _run_resolve("if __name__ == '__main__':\n    worker = object()\n")
        with pytest.raises(WebComPyException, match="does not define or export attribute 'worker'"):
            _run_resolve("if False:\n    worker = object()\n")

        # Reject top-level run_worker() calls (direct, class body, aliased, method, or under if IS_WORKER:)
        with pytest.raises(WebComPyException, match="calls 'run_worker\\(\\)' at module top level"):
            _run_resolve("worker = object()\nrun_worker(worker)\n")
        with pytest.raises(WebComPyException, match="calls 'run_worker\\(\\)' at module top level"):
            _run_resolve("worker = object()\nclass Bad:\n    run_worker(worker)\n")
        with pytest.raises(WebComPyException, match="calls 'run_worker\\(\\)' at module top level"):
            _run_resolve("worker = object()\nif IS_WORKER:\n    run_worker(worker)\n")
        with pytest.raises(WebComPyException, match="calls 'rw\\(\\)' at module top level"):
            _run_resolve("from webcompy.worker import run_worker as rw\nworker = object()\nrw(worker)\n")
        with pytest.raises(WebComPyException, match="calls 'run_worker\\(\\)' at module top level"):
            _run_resolve("import webcompy.worker as w\nworker = object()\nw.run_worker(worker)\n")

        # Package (__init__.py) takes precedence over sibling module (.py)
        (pkg_dir / "sub").mkdir()
        (pkg_dir / "sub" / "__init__.py").write_text("worker = object()\n", encoding="utf-8")
        (pkg_dir / "sub.py").write_text("other = 1\n", encoding="utf-8")
        app_pkg_prec = WebComPyApp(root_component=AstCheckRoot)
        app_pkg_prec.workers.register(WebWorker("calc", entrypoint="ast_ext.sub:worker"))
        resolve_worker_scripts(
            app_pkg_prec,
            app_package_path=tmp_path / "main_app",
            use_files_zip=True,
            worker_dep_archives={"calc": "worker_calc_deps-0+sha.12345678.zip"},
            worker_package_dirs={"calc": ("ast_ext", pkg_dir)},
        )

    def test_collect_dev_reload_dirs_and_run_server_pass_external_worker_dirs(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from webcompy_cli._server import _collect_dev_reload_dirs, run_server

        ext_a = tmp_path / "ext_alpha"
        (ext_a / "src" / "alpha_worker").mkdir(parents=True)
        (ext_a / "src" / "alpha_worker" / "__init__.py").write_text("", encoding="utf-8")

        ext_b = tmp_path / "ext_beta"
        ext_b.mkdir()
        (ext_b / "__init__.py").write_text("", encoding="utf-8")

        workers = [
            WebWorker("alpha", entrypoint="alpha_worker.entry:worker"),
            WebWorker("alpha_dup", entrypoint="alpha_worker.entry:worker"),
            WebWorker("beta", entrypoint="ext_beta.entry:worker"),
        ]
        _pkg_dir, app, config = _make_worker_project(tmp_path, workers=workers)
        config.workers = {
            "alpha": WorkerBuildConfig(package_path="../ext_alpha"),
            "alpha_dup": WorkerBuildConfig(package_path=ext_a),
            "beta": WorkerBuildConfig(package_path="../ext_beta"),
        }

        dirs = _collect_dev_reload_dirs(config, app=app)
        assert dirs == [
            str(config.app_package_path),
            str((ext_a / "src" / "alpha_worker").resolve()),
            str(ext_b.resolve()),
        ]

        captured: dict[str, Any] = {}

        def fake_uvicorn_run(target: Any, **kwargs: Any) -> None:
            captured["target"] = target
            captured.update(kwargs)

        monkeypatch.setattr("webcompy_cli._server.uvicorn.run", fake_uvicorn_run)
        with (
            patch("webcompy_cli._server.get_params", return_value=("start", {"dev": True})),
            patch("webcompy_cli._server.discover_config", return_value=config),
        ):
            run_server()

        assert captured["reload"] is True
        assert captured["reload_dirs"] == dirs
        assert len(captured["reload_dirs"]) == 3


class TestBuiltinExecutorEmission:
    def test_reserved_executor_name_and_prefix_collision_rejected(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        pkg_dir, app_prefix, _cfg = _make_worker_project(
            tmp_path / "prefix_collision",
            worker_source="worker = object()\n",
            workers=[WebWorker("custom", entrypoint="worker_pkg.workers:worker")],
        )
        with monkeypatch.context() as mp:
            mp.setattr("webcompy_cli._workers._worker_slug", lambda _n: "_wc_executor")
            with pytest.raises(WebComPyException, match="_wc_executor-"):
                resolve_worker_scripts(app_prefix, app_package_path=pkg_dir, use_files_zip=True)

        @define_component()
        def DummyRoot(_ctx: Any):
            return html.DIV({}, "ok")

        app_name = WebComPyApp(root_component=DummyRoot, config=WebComPyAppConfig())
        fake_worker = types.SimpleNamespace(
            name="__webcompy_executor__",
            script="",
            entrypoint="worker_pkg.workers:worker",
        )
        app_name._worker_registry = [fake_worker]  # type: ignore[assignment]
        with pytest.raises(WebComPyException, match="__webcompy_executor__"):
            resolve_worker_scripts(app_name, app_package_path=pkg_dir, use_files_zip=True)

    def test_executor_emission_split_prebuild_standalone_and_pwa(
        self,
        tmp_path: Path,
    ) -> None:
        from webcompy_cli import prebuild_app
        from webcompy_server import load_prebuild_manifest
        from webcompy_server._runtime_assets import RUNTIME_URL_PREFIX, load_runtime_manifest

        pkg_dir, app, _ = _make_worker_project(
            tmp_path / "pyodide",
            base_url="/app/",
            wheel_mode="split",
            workers=None,
            pwa=PWAConfig(precache="auto"),
        )
        mod = sys.modules.get("worker_pkg")
        del mod

        cache_assets = tmp_path / "rt_pyodide"
        (cache_assets / "pyodide").mkdir(parents=True)
        py_mjs = cache_assets / "pyodide" / "pyodide.mjs"
        py_asm = cache_assets / "pyodide" / "pyodide.asm.mjs"
        py_wasm = cache_assets / "pyodide" / "pyodide.asm.wasm"
        py_stdlib = cache_assets / "pyodide" / "python_stdlib.zip"
        py_lock = cache_assets / "pyodide" / "pyodide-lock.json"
        for f in (py_mjs, py_asm, py_wasm, py_stdlib, py_lock):
            f.write_text("export default {}", encoding="utf-8")

        def _fake_download(_pv: str, _cd: Path, **_kwargs: Any):
            return {
                "pyodide/pyodide.mjs": (py_mjs, "0" * 64),
                "pyodide/pyodide.asm.mjs": (py_asm, "1" * 64),
                "pyodide/pyodide.asm.wasm": (py_wasm, "2" * 64),
                "pyodide/python_stdlib.zip": (py_stdlib, "3" * 64),
                "pyodide/pyodide-lock.json": (py_lock, "4" * 64),
            }

        mod_path = pkg_dir / "app.py"
        spec = importlib.util.spec_from_file_location("split_standalone_pyodide", mod_path)
        assert spec is not None and spec.loader is not None
        app_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(app_mod)
        app_mod.app = app  # type: ignore[attr-defined]

        cfg = WebComPyBuildConfig(
            app_mod,
            dependencies=[],
            standalone=True,
            wheel_mode="split",
            prerender="static",
            pwa=PWAConfig(
                enabled=True,
                precache="auto",
                manifest=ManifestConfig(name="ExecutorApp", short_name="Exec"),
            ),
        )
        prebuilt_out = tmp_path / "out_pyodide"
        emit_py = tmp_path / "emitted_pyodide.py"

        with (
            patch("webcompy_cli._build.resolve_lockfile", return_value=(None, [], [])),
            patch("webcompy_cli._build.download_runtime_assets", side_effect=_fake_download),
        ):
            artifacts = resolve_build_artifacts(app, cfg)
            assert not artifacts.worker_script_map
            assert not artifacts.worker_script_files

            prebuild_app(app, cfg, output_dir=prebuilt_out, emit_python_path=emit_py, embed_resources=False)

        manifest = load_prebuild_manifest(prebuilt_out)
        assert manifest.worker_scripts == {}
        assert manifest.pyodide_version == PYODIDE_VERSION

        emitted_spec = importlib.util.spec_from_file_location("emitted_split_pyodide", emit_py)
        assert emitted_spec is not None and emitted_spec.loader is not None
        emitted_mod = importlib.util.module_from_spec(emitted_spec)
        emitted_spec.loader.exec_module(emitted_mod)
        assert dict(emitted_mod.PREBUILD.worker_scripts) == {}

        sw_text = (prebuilt_out / "public" / "sw.js").read_text(encoding="utf-8")
        cfg_line = next(line for line in sw_text.splitlines() if line.startswith("const CONFIG = "))
        sw_cfg = json.loads(cfg_line.removeprefix("const CONFIG = ").rstrip(";"))
        for hashed in load_runtime_manifest().values():
            assert f"{RUNTIME_URL_PREFIX}/{hashed}" in sw_cfg["precache"]


class TestSplitZipWorkerFwPruning:
    def test_split_zip_prunes_ui_only_for_non_ui_workers_and_wires_manifest_pwa_and_asgi(
        self,
        tmp_path: Path,
    ) -> None:
        import io

        from webcompy_cli import prebuild_app
        from webcompy_cli._pwa import precache_entries_for_artifacts
        from webcompy_server import create_prebuilt_asgi_app, load_prebuild_manifest

        pkg_dir, app, config = _make_worker_project(
            tmp_path,
            wheel_mode="split",
            workers=[
                WebWorker("data_only", entrypoint="worker_pkg.data_worker:worker"),
                WebWorker("ui_helper", entrypoint="worker_pkg.ui_worker:worker"),
            ],
            pwa=PWAConfig(
                enabled=True,
                precache="auto",
                manifest=ManifestConfig(name="WorkerApp", short_name="WApp"),
            ),
        )
        (pkg_dir / "data_worker.py").write_text(
            "import webcompy\nfrom webcompy.data import SqliteWorkerConnection\nworker = object()\n",
            encoding="utf-8",
        )
        (pkg_dir / "ui_leaf.py").write_text(
            "from webcompy.ui import Button\n",
            encoding="utf-8",
        )
        (pkg_dir / "ui_worker.py").write_text(
            "from .ui_leaf import Button\nworker = object()\n",
            encoding="utf-8",
        )

        artifacts = resolve_build_artifacts(app, config)
        assert artifacts.worker_fw_archives is not None
        assert set(artifacts.worker_fw_archives) == {"data_only"}
        pruned_name = artifacts.worker_fw_archives["data_only"]
        assert pruned_name.startswith("webcompy_worker-0+sha.")
        assert pruned_name.endswith(".zip")
        assert artifacts.extra_wheel_filenames is not None
        assert pruned_name not in artifacts.extra_wheel_filenames
        assert artifacts.app_package_files is not None
        assert pruned_name in artifacts.app_package_files

        with zipfile.ZipFile(io.BytesIO(artifacts.app_package_files[pruned_name][0])) as zf:
            names = set(zf.namelist())
            assert any(n.startswith("webcompy/data/") for n in names)
            assert not any(n.startswith("webcompy/ui/") for n in names)

        serving = create_asgi_app(app, config, mode="prod")
        with TestClient(serving.asgi) as client:
            html_resp = client.get("/")
            assert html_resp.status_code == 200
            marker = '<script type="application/json" id="wc-manifest">'
            raw_json = html_resp.text.split(marker, 1)[1].split("</script>", 1)[0]
            manifest_json = json.loads(raw_json)
            full_fw_url = f"/_webcompy-app-package/{artifacts.fw_wheel_filename}"
            pruned_fw_url = f"/_webcompy-app-package/{pruned_name}"
            data_files = manifest_json["workers"]["entries"]["data_only"]["config"]["files"]
            assert data_files[full_fw_url] is None
            assert data_files[pruned_fw_url] == "./_wc_fw"
            assert "config" not in manifest_json["workers"]["entries"]["ui_helper"]

            zip_resp = client.get(pruned_fw_url)
            assert zip_resp.status_code == 200

        prebuilt_dir = tmp_path / "prebuilt"
        prebuild_app(app, config, output_dir=prebuilt_dir, embed_resources=False)
        manifest = load_prebuild_manifest(prebuilt_dir)
        assert dict(manifest.worker_fw_archives) == {"data_only": pruned_name}
        prebuild_json = json.loads((prebuilt_dir / "prebuild.json").read_text(encoding="utf-8"))
        assert prebuild_json["worker_fw_archives"] == {"data_only": pruned_name}

        prebuilt_asgi = create_prebuilt_asgi_app(app, prebuilt_dir)
        with TestClient(prebuilt_asgi) as client:
            assert client.get(f"/_webcompy-app-package/{pruned_name}").status_code == 200
            pb_html = client.get("/")
            assert pb_html.status_code == 200
            raw_pb = pb_html.text.split(marker, 1)[1].split("</script>", 1)[0]
            pb_manifest = json.loads(raw_pb)
            pb_data_files = pb_manifest["workers"]["entries"]["data_only"]["config"]["files"]
            assert pb_data_files[full_fw_url] is None
            assert pb_data_files[pruned_fw_url] == "./_wc_fw"

        precache = precache_entries_for_artifacts(
            PWAConfig(enabled=True, precache="auto"),
            artifacts,
            dist_dir=prebuilt_dir / "public",
        )
        assert f"_webcompy-app-package/{artifacts.fw_wheel_filename}" in precache
        assert f"_webcompy-app-package/{pruned_name}" not in precache

    def test_prebuild_manifest_omits_empty_worker_fw_archives(self, tmp_path: Path) -> None:
        from webcompy_cli import prebuild_app
        from webcompy_server import load_prebuild_manifest

        pkg_dir, app, config = _make_worker_project(
            tmp_path,
            wheel_mode="split",
            workers=[WebWorker("ui_only", entrypoint="worker_pkg.ui_worker:worker")],
        )
        (pkg_dir / "ui_worker.py").write_text("from webcompy import ui\nworker = object()\n", encoding="utf-8")

        prebuilt_dir = tmp_path / "prebuilt_empty"
        prebuild_app(app, config, output_dir=prebuilt_dir, embed_resources=False)
        manifest = load_prebuild_manifest(prebuilt_dir)
        assert dict(manifest.worker_fw_archives) == {}
        prebuild_json = json.loads((prebuilt_dir / "prebuild.json").read_text(encoding="utf-8"))
        assert "worker_fw_archives" not in prebuild_json

    def test_single_file_mode_skips_worker_fw_archives(self, tmp_path: Path) -> None:
        import asyncio

        from webcompy_server._context import ServerRenderContext
        from webcompy_server._html import generate_html

        pkg_dir, app, config = _make_worker_project(
            tmp_path,
            wheel_mode="split",
            workers=[WebWorker("data_only", entrypoint="worker_pkg.data_worker:worker")],
        )
        (pkg_dir / "data_worker.py").write_text(
            "from webcompy.data import SqliteWorkerConnection\nworker = object()\n",
            encoding="utf-8",
        )
        config.single_file = True
        config.runtime_serving = "cdn"
        config.wasm_serving = "cdn"

        artifacts = resolve_build_artifacts(app, config)
        assert not artifacts.worker_fw_archives
        assert artifacts.app_package_files is not None
        assert not any(name.startswith("webcompy_worker-") for name in artifacts.app_package_files)

        ctx = ServerRenderContext(app)
        try:
            html_out = asyncio.run(
                generate_html(
                    ctx,
                    "worker_pkg",
                    False,
                    False,
                    artifacts.wheel_filename,
                    extra_wheel_filenames=artifacts.extra_wheel_filenames,
                    pyodide_package_names=artifacts.pyodide_package_names,
                    worker_scripts=artifacts.worker_script_map,
                    worker_fw_archives={"data_only": "webcompy_worker-0+sha.deadbeef.zip"},
                    single_file=True,
                    app_package_files=artifacts.app_package_files,
                    worker_script_files=artifacts.worker_script_files,
                )
            )
        finally:
            ctx.dispose()
        marker = '<script type="application/json" id="wc-manifest">'
        raw_json = html_out.split(marker, 1)[1].split("</script>", 1)[0]
        manifest_json = json.loads(raw_json)
        assert "config" not in manifest_json["workers"]["entries"]["data_only"]

    def test_external_worker_importing_app_ui_preserves_full_fw(self, tmp_path: Path) -> None:
        ext_root = tmp_path / "ext_ui_proj"
        (ext_root / "src" / "ext_ui").mkdir(parents=True)
        (ext_root / "src" / "ext_ui" / "__init__.py").write_text("", encoding="utf-8")
        (ext_root / "src" / "ext_ui" / "entry.py").write_text(
            "from worker_pkg.shared_ui import helper\nworker = helper\n",
            encoding="utf-8",
        )
        (ext_root / "pyproject.toml").write_text(
            '[project]\nname = "ext-ui"\nversion = "0.1.0"\ndependencies = ["webcompy"]\n',
            encoding="utf-8",
        )

        pkg_dir, app, config = _make_worker_project(
            tmp_path,
            wheel_mode="split",
            workers=[WebWorker("ext_ui_w", entrypoint="ext_ui.entry:worker")],
        )
        (pkg_dir / "shared_ui.py").write_text(
            "from webcompy.ui import Button\nhelper = Button\n",
            encoding="utf-8",
        )
        config.workers = {"ext_ui_w": WorkerBuildConfig(package_path="../ext_ui_proj")}

        artifacts = resolve_build_artifacts(app, config)
        assert not artifacts.worker_fw_archives
