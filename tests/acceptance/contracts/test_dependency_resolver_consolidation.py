from __future__ import annotations

import importlib.util
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Literal

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.elements import raw as html
from webcompy.worker import WebWorker
from webcompy_cli import prebuild_app
from webcompy_cli.config import WebComPyBuildConfig, WorkerBuildConfig
from webcompy_server import load_prebuild_manifest


def _read_pyodide_version() -> str:
    html_py = (
        Path(__file__).resolve().parents[3] / "packages" / "webcompy-server" / "src" / "webcompy_server" / "_html.py"
    )
    text = html_py.read_text(encoding="utf-8")
    match = re.search(r'^PYODIDE_VERSION\s*=\s*"([^"]+)"', text, flags=re.MULTILINE)
    assert match is not None, "Could not locate PYODIDE_VERSION in _html.py"
    return match.group(1)


def _create_app_project(
    tmp_path: Path,
    *,
    pkg_name: str,
    dependencies: list[str] | None = None,
    workers: list[WebWorker] | None = None,
    worker_configs: dict[str, WorkerBuildConfig] | None = None,
    wheel_mode: Literal["bundled", "split"] = "split",
    sources: dict[str, str] | None = None,
) -> tuple[Path, WebComPyApp, WebComPyBuildConfig]:
    pkg_dir = tmp_path / pkg_name
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "static").mkdir(exist_ok=True)

    pyodide_version = _read_pyodide_version()
    lock_cache = pkg_dir / ".webcompy_modules" / "pyodide-lock" / f"pyodide-lock-{pyodide_version}.json"
    lock_cache.parent.mkdir(parents=True, exist_ok=True)
    lock_cache.write_text(json.dumps({"packages": {}}), encoding="utf-8")

    for rel_path, content in (sources or {}).items():
        target = pkg_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    @define_component()
    def PruneRoot(_ctx: Any):
        return html.DIV({"id": "app"}, "ok")

    app = WebComPyApp(root_component=PruneRoot, config=WebComPyAppConfig())
    for worker in workers or ():
        app.workers.register(worker)

    mod_path = pkg_dir / "app.py"
    mod_path.write_text("", encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"{pkg_name}_{tmp_path.name}", mod_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.__dict__["app"] = app

    cfg = WebComPyBuildConfig(
        mod,
        dependencies=dependencies if dependencies is not None else [],
        workers=worker_configs or {},
        wheel_mode=wheel_mode,
        prerender="static",
    )
    return pkg_dir, app, cfg


@pytest.mark.spec("TEST-DEPRES-012")
def test_server_only_packages_rejected_in_four_package_topology(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _pkg_dir, app, browser_cfg = _create_app_project(
        tmp_path / "browser",
        pkg_name="dep_browser_app",
        dependencies=["webcompy-server"],
    )
    with pytest.raises(SystemExit) as exc_browser:
        prebuild_app(app, browser_cfg, output_dir=tmp_path / "out_browser", embed_resources=False)
    assert exc_browser.value.code == 1
    browser_err = capsys.readouterr().err
    assert "server-only" in browser_err
    assert "webcompy.data" in browser_err

    _w_dir, w_app, worker_cfg = _create_app_project(
        tmp_path / "worker",
        pkg_name="dep_worker_app",
        dependencies=[],
        workers=[WebWorker("db", entrypoint="dep_worker_app.db_worker:worker")],
        sources={"db_worker.py": "worker = object()\n"},
        worker_configs={"db": WorkerBuildConfig(dependencies=["webcompy_server"])},
    )
    with pytest.raises(SystemExit) as exc_worker:
        prebuild_app(w_app, worker_cfg, output_dir=tmp_path / "out_worker", embed_resources=False)
    assert exc_worker.value.code == 1
    worker_err = capsys.readouterr().err
    assert "server-only" in worker_err
    assert "webcompy.data" in worker_err


@pytest.mark.spec("TEST-DEPRES-013")
def test_worker_archives_prune_ui_only_when_unreferenced(tmp_path: Path) -> None:
    _pkg_dir, app, cfg = _create_app_project(
        tmp_path,
        pkg_name="prune_app",
        workers=[
            WebWorker("data_worker", entrypoint="prune_app.data_worker:worker"),
            WebWorker("ui_worker", entrypoint="prune_app.ui_worker:worker"),
        ],
        sources={
            "data_helper.py": "import webcompy\nfrom webcompy.data import QueryContract\n",
            "data_worker.py": "from .data_helper import QueryContract\nworker = object()\n",
            "ui_helper.py": "from webcompy.ui import Button\n",
            "ui_worker.py": "from prune_app.ui_helper import Button\nworker = object()\n",
        },
    )

    prebuilt_dir = tmp_path / "prebuilt"
    prebuild_app(app, cfg, output_dir=prebuilt_dir, embed_resources=False)

    manifest = load_prebuild_manifest(prebuilt_dir)
    assert "data_worker" in manifest.worker_fw_archives
    assert "ui_worker" not in manifest.worker_fw_archives

    pruned_name = manifest.worker_fw_archives["data_worker"]
    assert pruned_name.startswith("webcompy_worker-")
    full_name = manifest.fw_wheel_filename
    assert full_name.startswith("webcompy-")

    pruned_path = prebuilt_dir / "public" / "_webcompy-app-package" / pruned_name
    full_path = prebuilt_dir / "public" / "_webcompy-app-package" / full_name
    with zipfile.ZipFile(pruned_path) as zf:
        pruned_names = set(zf.namelist())
        assert any(n.startswith("webcompy/data/") for n in pruned_names)
        assert not any(n.startswith("webcompy/ui/") for n in pruned_names)
    with zipfile.ZipFile(full_path) as zf:
        full_names = set(zf.namelist())
        assert any(n.startswith("webcompy/ui/") for n in full_names)

    index_html = (prebuilt_dir / "public" / "index.html").read_text(encoding="utf-8")
    marker = '<script type="application/json" id="wc-manifest">'
    wc_manifest = json.loads(index_html.split(marker, 1)[1].split("</script>", 1)[0])
    data_files = wc_manifest["workers"]["entries"]["data_worker"]["config"]["files"]
    assert data_files[f"/_webcompy-app-package/{full_name}"] is None
    assert data_files[f"/_webcompy-app-package/{pruned_name}"] == "./_wc_fw"
    assert "config" not in wc_manifest["workers"]["entries"]["ui_worker"]


@pytest.mark.spec("TEST-DEPRES-013")
def test_worker_archives_prune_ui_and_flow_only_when_unreferenced(tmp_path: Path) -> None:
    _pkg_dir, app, cfg = _create_app_project(
        tmp_path,
        pkg_name="prune_flow_app",
        workers=[
            WebWorker("data_worker", entrypoint="prune_flow_app.data_worker:worker"),
            WebWorker("direct_flow_worker", entrypoint="prune_flow_app.direct_flow_worker:worker"),
            WebWorker("transitive_flow_worker", entrypoint="prune_flow_app.transitive_flow_worker:worker"),
        ],
        sources={
            "data_helper.py": "import webcompy\nfrom webcompy.data import QueryContract\n",
            "data_worker.py": "from .data_helper import QueryContract\nworker = object()\n",
            "flow_helper.py": "from webcompy.flow import define_flow_component\n",
            "direct_flow_worker.py": "import webcompy.flow\nworker = object()\n",
            "transitive_flow_worker.py": "from .flow_helper import define_flow_component\nworker = object()\n",
        },
    )

    prebuilt_dir = tmp_path / "prebuilt"
    prebuild_app(app, cfg, output_dir=prebuilt_dir, embed_resources=False)

    manifest = load_prebuild_manifest(prebuilt_dir)
    assert "data_worker" in manifest.worker_fw_archives
    assert "direct_flow_worker" not in manifest.worker_fw_archives
    assert "transitive_flow_worker" not in manifest.worker_fw_archives

    pruned_name = manifest.worker_fw_archives["data_worker"]
    assert pruned_name.startswith("webcompy_worker-")
    full_name = manifest.fw_wheel_filename
    assert full_name.startswith("webcompy-")

    pruned_path = prebuilt_dir / "public" / "_webcompy-app-package" / pruned_name
    full_path = prebuilt_dir / "public" / "_webcompy-app-package" / full_name
    with zipfile.ZipFile(pruned_path) as zf:
        pruned_names = set(zf.namelist())
        assert any(n.startswith("webcompy/data/") for n in pruned_names)
        assert not any(n.startswith("webcompy/ui/") for n in pruned_names)
        assert not any(n.startswith("webcompy/flow/") for n in pruned_names)
    with zipfile.ZipFile(full_path) as zf:
        full_names = set(zf.namelist())
        assert any(n.startswith("webcompy/data/") for n in full_names)
        assert any(n.startswith("webcompy/ui/") for n in full_names)
        assert any(n.startswith("webcompy/flow/") for n in full_names)
