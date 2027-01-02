# browser-dualrun: skip
"""Acceptance tests for zero-config single-script ``run`` and ``generate`` CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _run_cli(
    args: list[str],
    *,
    cwd: Path,
    env_extra: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", "webcompy", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


@pytest.mark.spec("TEST-CLI-057")
def test_run_command_validation_and_no_reload_startup(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    script = _write(
        tmp_path / "app.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import h1\n"
        "@define_component('acc-run-app')\n"
        "def AccRunApp(context: ComponentContext):\n"
        "    return h1['Run OK']\n",
    )
    assert _run_cli(["run", str(script), "--config", "cfg"], cwd=tmp_path).returncode != 0
    assert _run_cli(["run", str(script), "--port", "0"], cwd=tmp_path).returncode != 0
    assert _run_cli(["run", str(script), "--port", "70000"], cwd=tmp_path).returncode != 0

    empty = _write(tmp_path / "empty.py", "x = 1\n")
    bad_proc = _run_cli(["run", str(empty)], cwd=tmp_path, env_extra={"XDG_CACHE_HOME": str(cache_dir)})
    assert bad_proc.returncode != 0

    fake_pkg = tmp_path / "fake_uvicorn"
    _write(
        fake_pkg / "uvicorn.py",
        "import json, os\n"
        "def run(app, **kwargs):\n"
        "    with open(os.environ['RECORD_PATH'], 'w', encoding='utf-8') as f:\n"
        "        json.dump({'reload': kwargs.get('reload'), 'port': kwargs.get('port')}, f)\n",
    )
    record = tmp_path / "record.json"
    env_extra = {
        "XDG_CACHE_HOME": str(cache_dir),
        "PYTHONPATH": str(fake_pkg) + (os.pathsep + os.environ["PYTHONPATH"] if "PYTHONPATH" in os.environ else ""),
        "RECORD_PATH": str(record),
    }
    ok_proc = _run_cli(["run", str(script), "--port", "9123", "--no-reload"], cwd=tmp_path, env_extra=env_extra)
    assert ok_proc.returncode == 0, ok_proc.stderr
    recorded = json.loads(record.read_text(encoding="utf-8"))
    assert recorded == {"reload": False, "port": 9123}


@pytest.mark.spec("TEST-CLI-058")
def test_generate_single_script_output_paths_and_safety(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    work = tmp_path / "work"
    work.mkdir()
    keep = _write(work / "keep.txt", "untouched")
    script = _write(
        work / "demo.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import h1\n"
        "@define_component('acc-gen-demo')\n"
        "def AccGenDemo(context: ComponentContext):\n"
        "    return h1['Demo']\n",
    )
    env_extra = {"XDG_CACHE_HOME": str(cache_dir)}

    p1 = _run_cli(["generate", str(script), "--single-file"], cwd=work, env_extra=env_extra)
    assert p1.returncode == 0, p1.stderr
    assert (work / "demo.html").is_file()
    assert not (work / "dist").exists()
    assert keep.read_text(encoding="utf-8") == "untouched"

    reports_keep = _write(work / "reports" / "stay.txt", "stay")
    p2 = _run_cli(
        ["generate", str(script), "--single-file", "--out", "reports/out.html"],
        cwd=work,
        env_extra=env_extra,
    )
    assert p2.returncode == 0, p2.stderr
    assert (work / "reports" / "out.html").is_file()
    assert reports_keep.read_text(encoding="utf-8") == "stay"

    assert _run_cli(["generate", str(script), "--dist", "."], cwd=work, env_extra=env_extra).returncode != 0
    assert _run_cli(["generate", str(script), "--config", "cfg"], cwd=work, env_extra=env_extra).returncode != 0
    assert _run_cli(["generate", "--out", "a.html"], cwd=work, env_extra=env_extra).returncode != 0
    assert _run_cli(["generate", "--dep", "httpx"], cwd=work, env_extra=env_extra).returncode != 0
    assert (
        _run_cli(
            ["generate", str(script), "--single-file", "--out", "a.html", "--dist", "b"],
            cwd=work,
            env_extra=env_extra,
        ).returncode
        != 0
    )
    assert keep.read_text(encoding="utf-8") == "untouched"


@pytest.mark.spec("TEST-CLI-059")
def test_single_script_entrypoint_resolution_and_flow(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    env_extra = {"XDG_CACHE_HOME": str(cache_dir)}
    flow_script = _write(
        tmp_path / "flow_demo.py",
        "from webcompy.flow import FlowUI, define_flow_component\n"
        "@define_flow_component('acc-flow-demo')\n"
        "def AccFlowDemo(ui: FlowUI):\n"
        "    ui.heading('Flow Entrypoint')\n",
    )
    proc = _run_cli(["generate", str(flow_script), "--single-file"], cwd=tmp_path, env_extra=env_extra)
    assert proc.returncode == 0, proc.stderr
    html = (tmp_path / "flow_demo.html").read_text(encoding="utf-8")
    assert "Flow Entrypoint" in html

    multi = _write(
        tmp_path / "multi_demo.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('acc-m-one')\n"
        "def First(context: ComponentContext):\n"
        "    return p['One']\n"
        "@define_component('acc-m-two')\n"
        "def Second(context: ComponentContext):\n"
        "    return p['Two']\n",
    )
    assert _run_cli(["generate", str(multi), "--single-file"], cwd=tmp_path, env_extra=env_extra).returncode != 0
    p_attr = _run_cli(["generate", f"{multi}:Second", "--single-file"], cwd=tmp_path, env_extra=env_extra)
    assert p_attr.returncode == 0, p_attr.stderr
    assert "Two" in (tmp_path / "multi_demo.html").read_text(encoding="utf-8")


@pytest.mark.spec("TEST-CLI-060")
def test_pep723_host_packages_excluded_and_invalid_blocks_rejected(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    env_extra = {"XDG_CACHE_HOME": str(cache_dir)}
    valid = _write(
        tmp_path / "host_only.py",
        "# /// script\n"
        '# dependencies = ["webcompy", "webcompy-cli", "webcompy-server", "webcompy-testing"]\n'
        "# ///\n"
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('acc-host-only')\n"
        "def AccHostOnly(context: ComponentContext):\n"
        "    return p['Zero Deps']\n",
    )
    assert _run_cli(["generate", str(valid), "--single-file"], cwd=tmp_path, env_extra=env_extra).returncode == 0

    bad_toml = _write(
        tmp_path / "bad_toml.py",
        "# /// script\n# [broken\n# ///\n",
    )
    assert _run_cli(["generate", str(bad_toml), "--single-file"], cwd=tmp_path, env_extra=env_extra).returncode != 0

    dup_block = _write(
        tmp_path / "dup.py",
        "# /// script\n# dependencies = []\n# ///\n# /// script\n# dependencies = []\n# ///\n",
    )
    assert _run_cli(["generate", str(dup_block), "--single-file"], cwd=tmp_path, env_extra=env_extra).returncode != 0


@pytest.mark.spec("TEST-CLI-061")
def test_pep723_tool_webcompy_precedence_and_fail_closed(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    env_extra = {"XDG_CACHE_HOME": str(cache_dir)}
    valid = _write(
        tmp_path / "cfg_demo.py",
        "# /// script\n"
        "# [tool.webcompy]\n"
        "# single_file = true\n"
        '# out = "from_pep.html"\n'
        "# ///\n"
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('acc-cfg-demo')\n"
        "def AccCfgDemo(context: ComponentContext):\n"
        "    return p['Config OK']\n",
    )
    p_pep = _run_cli(["generate", str(valid)], cwd=tmp_path, env_extra=env_extra)
    assert p_pep.returncode == 0, p_pep.stderr
    assert (tmp_path / "from_pep.html").is_file()

    p_override = _run_cli(["generate", str(valid), "--dist", "cli_dir"], cwd=tmp_path, env_extra=env_extra)
    assert p_override.returncode == 0, p_override.stderr
    assert (tmp_path / "cli_dir" / "index.html").is_file()

    bad_key = _write(
        tmp_path / "bad_key.py",
        "# /// script\n# [tool.webcompy]\n# typo_option = true\n# ///\n",
    )
    assert _run_cli(["generate", str(bad_key)], cwd=tmp_path, env_extra=env_extra).returncode != 0

    bad_port = _write(
        tmp_path / "bad_port.py",
        "# /// script\n# [tool.webcompy]\n# port = true\n# ///\n",
    )
    assert _run_cli(["generate", str(bad_port)], cwd=tmp_path, env_extra=env_extra).returncode != 0


@pytest.mark.spec("TEST-CLI-062")
def test_single_script_isolates_env_and_uses_os_cache_dir(tmp_path: Path) -> None:
    cache_dir = tmp_path / "xdg_cache"
    work = tmp_path / "isolated"
    work.mkdir()
    _write(work / ".env", "API_KEY=secret-value\n")
    script = _write(
        work / "iso.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('acc-iso-demo')\n"
        "def AccIsoDemo(context: ComponentContext):\n"
        "    return p['Isolated']\n",
    )
    proc = _run_cli(
        ["generate", str(script), "--single-file"],
        cwd=work,
        env_extra={"XDG_CACHE_HOME": str(cache_dir)},
    )
    assert proc.returncode == 0, proc.stderr
    assert (work / "iso.html").is_file()
    assert not (work / ".webcompy_modules").exists()
    assert not (work / "webcompy-lock.json").exists()
    assert (cache_dir / "webcompy" / "script-cache").is_dir()


@pytest.mark.spec("TEST-CLI-063")
def test_run_reload_scoping_and_metadata_reparse(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    sibling = _write(tmp_path / "sibling.py", "S = 1\n")
    script = _write(
        tmp_path / "live.py",
        "# /// script\n"
        "# [tool.webcompy]\n"
        "# port = 9001\n"
        "# ///\n"
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('acc-live-demo')\n"
        "def AccLiveDemo(context: ComponentContext):\n"
        "    return p['Live V1']\n",
    )
    fake_pkg = tmp_path / "fake_uvicorn"
    _write(fake_pkg / "uvicorn" / "__init__.py", "")
    _write(fake_pkg / "uvicorn" / "supervisors" / "__init__.py", "")
    _write(
        fake_pkg / "uvicorn" / "supervisors" / "basereload.py",
        "import asyncio, importlib, json, os, httpx\n"
        "class BaseReload:\n"
        "    def __init__(self, config, target, sockets):\n"
        "        self.config = config\n"
        "        self.target = target\n"
        "        self.sockets = sockets\n"
        "    def pause(self):\n"
        "        return None\n"
        "    def should_restart(self):\n"
        "        raise NotImplementedError\n"
        "    def run(self):\n"
        "        mod_name, fn_name = self.config.app.split(':')\n"
        "        factory = getattr(importlib.import_module(mod_name), fn_name)\n"
        "        async def fetch(asgi):\n"
        "            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=asgi), base_url='http://test') as c:\n"
        "                return (await c.get('/')).text\n"
        "        v1_html = asyncio.run(fetch(factory()))\n"
        "        assert self.should_restart() is None\n"
        "        with open(os.environ['SIBLING_PATH'], 'w', encoding='utf-8') as f:\n"
        "            f.write('S = 22222\\n')\n"
        "        sibling_changed = self.should_restart()\n"
        "        with open(os.environ['SCRIPT_PATH'], 'w', encoding='utf-8') as f:\n"
        "            f.write(\n"
        "                '# /// script\\n# [tool.webcompy]\\n# port = 9999\\n# wheel_mode = \"split\"\\n# ///\\n'\n"
        "                'from webcompy.components import ComponentContext, define_component\\n'\n"
        "                'from webcompy.elements import p\\n'\n"
        "                \"@define_component('acc-live-demo')\\n\"\n"
        "                'def AccLiveDemo(context: ComponentContext):\\n'\n"
        "                \"    return p['Live V2']\\n\"\n"
        "            )\n"
        "        target_changed = self.should_restart()\n"
        "        v2_html = asyncio.run(fetch(factory()))\n"
        "        with open(os.environ['RECORD_PATH'], 'w', encoding='utf-8') as f:\n"
        "            json.dump({\n"
        "                'port': self.config.port,\n"
        "                'sibling_changed': bool(sibling_changed),\n"
        "                'target_changed': [str(p) for p in (target_changed or [])],\n"
        "                'has_v1': 'Live V1' in v1_html,\n"
        "                'has_v2': 'Live V2' in v2_html,\n"
        "                'has_split': 'sys_path_prepend' in v2_html,\n"
        "            }, f)\n",
    )
    _write(
        fake_pkg / "uvicorn" / "__init__.py",
        "class Config:\n"
        "    def __init__(self, app, host='127.0.0.1', port=8000, reload=False, factory=False):\n"
        "        self.app = app\n"
        "        self.host = host\n"
        "        self.port = port\n"
        "        self.reload = reload\n"
        "        self.factory = factory\n"
        "    def bind_socket(self):\n"
        "        return None\n"
        "class Server:\n"
        "    def __init__(self, config):\n"
        "        self.config = config\n"
        "    def run(self, sockets=None):\n"
        "        return None\n"
        "def run(app, **kwargs):\n"
        "    raise AssertionError('Expected targeted BaseReload supervisor')\n",
    )
    record = tmp_path / "reload_record.json"
    env_extra = {
        "XDG_CACHE_HOME": str(cache_dir),
        "PYTHONPATH": str(fake_pkg) + (os.pathsep + os.environ["PYTHONPATH"] if "PYTHONPATH" in os.environ else ""),
        "RECORD_PATH": str(record),
        "SCRIPT_PATH": str(script),
        "SIBLING_PATH": str(sibling),
    }
    proc = _run_cli(["run", str(script), "--port", "9005"], cwd=tmp_path, env_extra=env_extra)
    assert proc.returncode == 0, proc.stderr
    rec = json.loads(record.read_text(encoding="utf-8"))
    assert rec["port"] == 9005
    assert rec["sibling_changed"] is False
    assert rec["target_changed"] == [str(script.resolve())]
    assert rec["has_v1"] is True
    assert rec["has_v2"] is True
    assert rec["has_split"] is True


@pytest.mark.spec("TEST-SINGLEHTML-008")
def test_single_file_html_output_project_and_script_paths(tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    env_extra = {"XDG_CACHE_HOME": str(cache_dir)}
    work = tmp_path / "sf"
    work.mkdir()
    keep = _write(work / "notes.txt", "keep")
    script = _write(
        work / "report.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import h1\n"
        "@define_component('acc-sf-report')\n"
        "def AccSfReport(context: ComponentContext):\n"
        "    return h1['Report']\n",
    )

    p1 = _run_cli(["generate", str(script), "--single-file"], cwd=work, env_extra=env_extra)
    assert p1.returncode == 0, p1.stderr
    html = (work / "report.html").read_text(encoding="utf-8")
    assert '<script type="application/json" id="wc-manifest">' in html
    assert "<script src=" not in html
    assert not (work / "dist").exists()
    assert keep.read_text(encoding="utf-8") == "keep"

    p2 = _run_cli(
        ["generate", str(script), "--single-file", "--dist", "public"],
        cwd=work,
        env_extra=env_extra,
    )
    assert p2.returncode == 0, p2.stderr
    assert (work / "public" / "index.html").is_file()

    proj = tmp_path / "proj"
    assert (
        _run_cli(
            ["init", str(proj), "--mode", "single-file", "--no-pyproject", "--yes"],
            cwd=tmp_path,
            env_extra=env_extra,
        ).returncode
        == 0
    )
    assert _run_cli(["generate"], cwd=proj, env_extra=env_extra).returncode == 0
    assert (proj / "app" / "dist" / "index.html").is_file()
