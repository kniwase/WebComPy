from __future__ import annotations

import ast
import asyncio
import importlib
import shutil
import subprocess
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html
from webcompy.exception import WebComPyException
from webcompy.ports._remote._boot import _ACTIVE_APP_WORKERS, run_app_worker
from webcompy.worker import WebWorker
from webcompy_cli._build import resolve_build_artifacts
from webcompy_cli._utils import get_webcompy_packge_dir
from webcompy_cli._wheel_builder import make_mpy_renderer_zip
from webcompy_cli._workers import (
    generate_app_worker_bootstrap_source,
    resolve_worker_scripts,
)
from webcompy_cli.config import WebComPyBuildConfig


@define_component()
def HybridBuildSampleRoot(_ctx: ComponentContext[None]):
    return html.DIV({"id": "hello"}, "Hybrid Hello")


@define_component()
def FailingBootRoot(_ctx: ComponentContext[None]):
    raise RuntimeError("boom in worker render")


def test_make_mpy_renderer_zip_is_deterministic_and_isolated(tmp_path: Path) -> None:
    src_pkg = get_webcompy_packge_dir()
    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    out1.mkdir()
    out2.mkdir()

    zip1 = make_mpy_renderer_zip(src_pkg, out1)
    zip2 = make_mpy_renderer_zip(src_pkg, out2)

    assert zip1.name.startswith("webcompy_mpy-0+sha.")
    assert zip1.name.endswith(".zip")
    assert zip1.name == zip2.name
    assert zip1.read_bytes() == zip2.read_bytes()
    assert zip1.stat().st_size < 50_000

    with zipfile.ZipFile(zip1, "r") as zf:
        names = zf.namelist()
        assert names == sorted(names)
        assert names[0] == "webcompy/__init__.py"
        for name in names[1:]:
            assert name.startswith("webcompy/_mpy_renderer/")
            assert name.endswith(".py")
        assert not any(".dist-info" in name for name in names)
        for info in zf.infolist():
            assert info.date_time == (1980, 1, 1, 0, 0, 0)
            assert info.compress_type == zipfile.ZIP_DEFLATED
            assert info.create_system == 3
            assert info.external_attr == (0o100644 << 16)
            src_text = zf.read(info.filename).decode("utf-8")
            tree = ast.parse(src_text, filename=info.filename)
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    assert node.module not in ("__future__", "importlib", "typing"), (
                        f"Unsupported MicroPython import {node.module!r} in {info.filename}"
                    )
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        assert alias.name.split(".", 1)[0] not in ("importlib", "typing"), (
                            f"Unsupported MicroPython import {alias.name!r} in {info.filename}"
                        )

    # Hash remains unchanged when non-_mpy_renderer files change
    copied_pkg = tmp_path / "pkg_copy"
    shutil.copytree(src_pkg, copied_pkg)
    (copied_pkg / "__init__.py").write_text("# edited unrelated init\n", encoding="utf-8")
    out3 = tmp_path / "out3"
    out3.mkdir()
    zip3 = make_mpy_renderer_zip(copied_pkg, out3)
    assert zip3.name == zip1.name

    # Importing webcompy._mpy_renderer.boot from extracted zip does not run full webcompy.__init__
    extract_dir = tmp_path / "extracted_mpy"
    with zipfile.ZipFile(zip1, "r") as zf:
        zf.extractall(extract_dir)
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys, webcompy; "
                "assert not hasattr(webcompy, 'WebComPyApp'); "
                "import webcompy._mpy_renderer.boot as b; "
                "assert hasattr(b, 'boot_hybrid_main')"
            ),
        ],
        cwd=extract_dir,
        env={"PATH": "", "PYTHONPATH": str(extract_dir)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Isolated import failed:\n{proc.stderr}"


class _FakePort:
    def __init__(self) -> None:
        self.onmessage: Any = None
        self.started: bool = False
        self.closed: bool = False
        self.sent: list[Any] = []
        self.on_sent: Any = None

    def start(self) -> None:
        self.started = True

    def close(self) -> None:
        self.closed = True

    def postMessage(self, msg: Any) -> None:
        self.sent.append(msg)
        if callable(self.on_sent):
            self.on_sent(msg)


@dataclass
class _FakeEvent:
    data: Any
    ports: Any = None


class _FakeJsNamespace:
    class Object:
        @staticmethod
        def fromEntries(x: Any) -> Any:
            return x


class _FakeWorkerGlobal:
    def __init__(self) -> None:
        self.onmessage: Any = None


def test_run_app_worker_handshake_and_boot() -> None:
    async def _run() -> None:
        _ACTIVE_APP_WORKERS.clear()
        app = WebComPyApp(root_component=HybridBuildSampleRoot)
        worker_global = _FakeWorkerGlobal()
        port = _FakePort()

        def _deliver_boot_immediately(msg: Any) -> None:
            if msg.get("type") == "__webcompy_ready__":
                assert port.onmessage is not None
                port.onmessage(
                    _FakeEvent(
                        data={
                            "type": "boot_app",
                            "v": 1,
                            "snapshot": {
                                "t": 1,
                                "id": "mount",
                                "tag": "div",
                                "attrs": {"id": "webcompy-app"},
                                "ch": [],
                            },
                            "location": {"pathname": "/", "search": "", "hash": "", "state": None},
                        }
                    )
                )

        port.on_sent = _deliver_boot_immediately
        run_app_worker(app, worker_global=worker_global, js_mod=_FakeJsNamespace())
        assert worker_global.onmessage is not None

        worker_global.onmessage(_FakeEvent(data={"type": "wc_init", "name": "__app__"}, ports=[port]))
        assert worker_global.onmessage is None
        assert port.started is True

        state = _ACTIVE_APP_WORKERS[-1]
        assert state["boot_task"] is not None
        await state["boot_task"]
        if state["context"] is not None:
            state["context"].dispose()

        msg_types = [m.get("type") for m in port.sent]
        assert msg_types[0] == "__webcompy_ready__"
        assert "patch" in msg_types
        assert msg_types[-1] == "hydrated"

    asyncio.run(_run())


def test_run_app_worker_reports_worker_error_on_render_failure() -> None:
    async def _run() -> None:
        _ACTIVE_APP_WORKERS.clear()
        app = WebComPyApp(root_component=FailingBootRoot)
        worker_global = _FakeWorkerGlobal()
        port = _FakePort()

        run_app_worker(app, worker_global=worker_global, js_mod=_FakeJsNamespace())
        worker_global.onmessage(_FakeEvent(data={"type": "wc_init", "name": "__app__"}, ports=[port]))
        port.onmessage(
            _FakeEvent(
                data={
                    "type": "boot_app",
                    "v": 1,
                    "location": {"pathname": "/", "search": "", "hash": "", "state": None},
                }
            )
        )
        state = _ACTIVE_APP_WORKERS[-1]
        assert state["boot_task"] is not None
        await state["boot_task"]

        err_msgs = [m for m in port.sent if m.get("type") == "worker_error"]
        assert len(err_msgs) == 1
        assert "boom in worker render" in err_msgs[0]["error"]

    asyncio.run(_run())


def test_run_app_worker_rejects_outside_worker_without_override() -> None:
    app = WebComPyApp(root_component=HybridBuildSampleRoot)
    with pytest.raises(WebComPyException, match="worker_global"):
        run_app_worker(app)


def test_generate_app_worker_bootstrap_source_and_reserved_name() -> None:
    bundled_zip = generate_app_worker_bootstrap_source(
        "my_app",
        app_var="my_app_obj",
        use_files_zip=True,
        extra_wheel_filenames=None,
        profile=True,
    )
    assert bundled_zip == generate_app_worker_bootstrap_source(
        "my_app",
        app_var="my_app_obj",
        use_files_zip=True,
        extra_wheel_filenames=None,
        profile=True,
    )
    assert 'sys.path.insert(0, ".")' in bundled_zip
    assert "time.perf_counter()" in bundled_zip
    assert "'my_app.app'" in bundled_zip
    assert "'my_app_obj'" in bundled_zip
    assert '_app_instance._profile_data["pyscript_ready"] = _pyscript_ready' in bundled_zip
    assert "from webcompy.ports._remote._boot import run_app_worker" in bundled_zip
    assert "run_app_worker(_app_instance)" in bundled_zip

    split_zip = generate_app_worker_bootstrap_source(
        "my_app",
        use_files_zip=True,
        extra_wheel_filenames=["webcompy-0+sha.12345678.zip"],
        profile=False,
    )
    assert 'sys.path[:0] = ["./_wc_app", "./_wc_fw"]' in split_zip
    assert "perf_counter" not in split_zip

    whl_src = generate_app_worker_bootstrap_source("my_app", use_files_zip=False)
    assert "sys.path" not in whl_src
    assert "run_app_worker(_app_instance)" in whl_src

    app = WebComPyApp(root_component=HybridBuildSampleRoot)
    app.workers.register(WebWorker("__app__", script="/custom.py"))
    with pytest.raises(WebComPyException, match="__app__"):
        resolve_worker_scripts(app, app_package_path=None, use_files_zip=True)


def _create_sample_project(tmp_path: Path, pkg_name: str = "sample_hybrid_app") -> tuple[Path, Any]:
    pkg_dir = tmp_path / pkg_name
    pkg_dir.mkdir()
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "app.py").write_text(
        "from webcompy.app import WebComPyApp\n"
        "from webcompy.components import define_component\n"
        "from webcompy.elements import html\n"
        "@define_component()\n"
        "def SampleHybridRoot(_ctx):\n"
        "    return html.DIV({}, 'Hi')\n"
        "app = WebComPyApp(root_component=SampleHybridRoot)\n",
        encoding="utf-8",
    )
    return pkg_dir, importlib.import_module(f"{pkg_name}.app")


@pytest.mark.parametrize("wheel_mode", ["bundled", "split"])
def test_resolve_build_artifacts_hybrid_isolation_and_pyodide_parity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    wheel_mode: str,
) -> None:
    monkeypatch.syspath_prepend(str(tmp_path))
    _pkg_dir, app_mod = _create_sample_project(tmp_path, pkg_name=f"hyb_{wheel_mode}_pkg")

    py_cfg = WebComPyBuildConfig(
        app_module=app_mod,
        dependencies=[],
        wheel_mode=wheel_mode,  # type: ignore[arg-type]
        runtime_mode="pyodide",
    )
    with patch("webcompy_cli._build.resolve_lockfile", return_value=(None, [], [])):
        py_art = resolve_build_artifacts(app_mod.app, py_cfg)

    assert py_art.runtime_mode == "pyodide"
    assert py_art.mpy_wheel_filename is None
    assert py_art.app_worker_script is None
    assert py_art.app_package_files is not None
    assert not any(k.startswith("webcompy_mpy-") for k in py_art.app_package_files)
    assert py_art.worker_script_files is not None
    assert py_art.worker_script_map is not None
    assert list(py_art.worker_script_map.keys()) == ["__webcompy_executor__"]
    assert py_art.worker_script_map["__webcompy_executor__"].startswith("_wc_executor-")
    assert py_art.worker_script_map["__webcompy_executor__"] in py_art.worker_script_files

    hyb_cfg = WebComPyBuildConfig(
        app_module=app_mod,
        dependencies=[],
        wheel_mode=wheel_mode,  # type: ignore[arg-type]
        runtime_mode="micropython-worker",
    )
    with patch("webcompy_cli._build.resolve_lockfile", return_value=(None, [], [])):
        hyb_art = resolve_build_artifacts(app_mod.app, hyb_cfg)

    assert hyb_art.runtime_mode == "micropython-worker"
    assert hyb_art.mpy_wheel_filename is not None
    assert hyb_art.mpy_wheel_filename.startswith("webcompy_mpy-0+sha.")
    assert hyb_art.app_package_files is not None
    assert hyb_art.mpy_wheel_filename in hyb_art.app_package_files
    assert hyb_art.extra_wheel_filenames is None or hyb_art.mpy_wheel_filename not in hyb_art.extra_wheel_filenames
    assert hyb_art.app_worker_script is not None
    assert hyb_art.app_worker_script.startswith("_wc_app_worker-")
    assert hyb_art.worker_script_files is not None
    assert hyb_art.app_worker_script in hyb_art.worker_script_files
    assert hyb_art.worker_script_map is not None
    assert list(hyb_art.worker_script_map.keys()) == ["__webcompy_executor__"]
    assert hyb_art.worker_script_map["__webcompy_executor__"].startswith("_wc_executor-")
    assert hyb_art.worker_script_map["__webcompy_executor__"] in hyb_art.worker_script_files

    script_text = hyb_art.worker_script_files[hyb_art.app_worker_script][0].decode("utf-8")
    assert "run_app_worker" in script_text
    if wheel_mode == "split":
        assert hyb_art.extra_wheel_filenames == [hyb_art.fw_wheel_filename]
        assert "./_wc_fw" in script_text
