# browser-dualrun: skip
"""Unit tests for single-script ``run`` and ``generate`` CLI integration."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest

from webcompy_cli._argparser import get_params
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._generate import generate_static_site
from webcompy_cli._server import (
    _DEV_SERVER_ARGS_ENV,
    _create_dev_asgi_app,
    _create_single_file_reloader,
    run_script_server,
)


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _parse_cli(monkeypatch: pytest.MonkeyPatch, argv: list[str]):
    monkeypatch.setattr(sys, "argv", ["webcompy", *argv])
    return get_params()


def test_run_parser_flags_and_rejections(monkeypatch: pytest.MonkeyPatch) -> None:
    cmd, args = _parse_cli(
        monkeypatch,
        [
            "run",
            "app.py:MyComp",
            "--no-reload",
            "--port",
            "9123",
            "--dep",
            "numpy",
            "--dep",
            "httpx",
            "--no-serve-all-deps",
            "--wasm-serving",
            "local",
            "--runtime-serving",
            "cdn",
            "--standalone",
            "--wheel-mode",
            "split",
        ],
    )
    assert cmd == "run"
    assert args["target"] == "app.py:MyComp"
    assert args["no_reload"] is True
    assert args["port"] == 9123
    assert args["dep"] == ["numpy", "httpx"]
    assert args["serve_all_deps"] is False
    assert args["wasm_serving"] == "local"
    assert args["runtime_serving"] == "cdn"
    assert args["standalone"] is True
    assert args["wheel_mode"] == "split"

    with pytest.raises(SystemExit):
        _parse_cli(monkeypatch, ["run", "app.py", "--config", "my.config"])
    with pytest.raises(SystemExit):
        _parse_cli(monkeypatch, ["run", "app.py", "--port", "0"])
    with pytest.raises(SystemExit):
        _parse_cli(monkeypatch, ["run", "app.py", "--port", "65536"])


def test_generate_parser_flags_and_rejections(monkeypatch: pytest.MonkeyPatch) -> None:
    cmd, args = _parse_cli(
        monkeypatch,
        ["generate", "app.py", "--single-file", "--out", "report.html", "--dep", "pandas"],
    )
    assert cmd == "generate"
    assert args["target"] == "app.py"
    assert args["single_file"] is True
    assert args["out"] == "report.html"
    assert args["dep"] == ["pandas"]

    with pytest.raises(SystemExit):
        _parse_cli(monkeypatch, ["generate", "app.py", "--config", "my.config"])
    with pytest.raises(SystemExit):
        _parse_cli(monkeypatch, ["generate", "--out", "report.html"])
    with pytest.raises(SystemExit):
        _parse_cli(monkeypatch, ["generate", "--dep", "httpx"])
    with pytest.raises(SystemExit):
        _parse_cli(monkeypatch, ["generate", "app.py", "--single-file", "--out", "a.html", "--dist", "public"])


def test_generate_single_script_output_matrix(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    keep = _write(work / "keep.txt", "do-not-delete")
    script = _write(
        work / "hello.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import h1\n"
        "@define_component('cli-gen-hello')\n"
        "def CliGenHello(context: ComponentContext):\n"
        "    return h1['Single Script']\n",
    )

    monkeypatch.setattr(sys, "argv", ["webcompy", "generate", str(script), "--single-file"])
    asyncio.run(generate_static_site())
    assert (work / "hello.html").is_file()
    assert not (work / "dist").exists()
    assert keep.read_text(encoding="utf-8") == "do-not-delete"
    assert '<script type="application/json" id="wc-manifest">' in (work / "hello.html").read_text(encoding="utf-8")

    reports_keep = _write(work / "reports" / "stay.txt", "stay-intact")
    monkeypatch.setattr(
        sys,
        "argv",
        ["webcompy", "generate", str(script), "--single-file", "--out", "reports/out.html"],
    )
    asyncio.run(generate_static_site())
    assert (work / "reports" / "out.html").is_file()
    assert reports_keep.read_text(encoding="utf-8") == "stay-intact"

    monkeypatch.setattr(
        sys,
        "argv",
        ["webcompy", "generate", str(script), "--single-file", "--dist", "public"],
    )
    asyncio.run(generate_static_site())
    assert (work / "public" / "index.html").is_file()

    monkeypatch.setattr(sys, "argv", ["webcompy", "generate", str(script)])
    asyncio.run(generate_static_site())
    assert (work / "dist" / "index.html").is_file()

    monkeypatch.setattr(sys, "argv", ["webcompy", "generate", str(script), "--dist", "ssg_out"])
    asyncio.run(generate_static_site())
    assert (work / "ssg_out" / "index.html").is_file()

    monkeypatch.setattr(sys, "argv", ["webcompy", "generate", str(script), "--dist", "."])
    with pytest.raises(WebComPyCliException, match="current working directory"):
        asyncio.run(generate_static_site())
    assert keep.read_text(encoding="utf-8") == "do-not-delete"


def test_generate_single_script_cross_source_pep723_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    script = _write(
        work / "pep.py",
        "# /// script\n"
        "# dependencies = ['webcompy']\n"
        "# [tool.webcompy]\n"
        '# dist = "pep_public"\n'
        "# single_file = true\n"
        "# ///\n"
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('cli-pep-hello')\n"
        "def CliPepHello(context: ComponentContext):\n"
        "    return p['PEP Override']\n",
    )

    monkeypatch.setattr(sys, "argv", ["webcompy", "generate", str(script), "--out", "override.html"])
    asyncio.run(generate_static_site())
    assert (work / "override.html").is_file()
    assert not (work / "pep_public").exists()


def test_run_script_server_reload_config_and_cleanup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    script = _write(
        tmp_path / "dev_app.py",
        "# /// script\n"
        "# [tool.webcompy]\n"
        "# port = 9010\n"
        "# single_file = true\n"
        '# out = "ignored.html"\n'
        "# ///\n"
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('cli-run-hello')\n"
        "def CliRunHello(context: ComponentContext):\n"
        "    return p['Run V1']\n",
    )

    captured: dict[str, Any] = {}

    async def _fetch_root(asgi_app: Any) -> str:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=asgi_app), base_url="http://test") as client:
            resp = await client.get("/")
            assert resp.status_code == 200
            return resp.text

    def fake_reloader(target_import: str, *, host: str, port: int, watch_file: Path) -> None:
        captured["target"] = target_import
        captured["host"] = host
        captured["port"] = port
        captured["watch_file"] = watch_file
        env_raw = os.environ.get(_DEV_SERVER_ARGS_ENV)
        assert env_raw is not None
        captured["env_raw"] = env_raw
        payload = json.loads(env_raw)
        captured["staging_root"] = Path(payload["script_target"]["staging_root"])
        captured["locked_port"] = payload["script_target"]["locked_port"]
        rebuilt_asgi = _create_dev_asgi_app()
        captured["v1_html"] = asyncio.run(_fetch_root(rebuilt_asgi))

        _write(
            script,
            "# /// script\n"
            "# [tool.webcompy]\n"
            "# port = 9999\n"
            '# wheel_mode = "split"\n'
            "# ///\n"
            "from webcompy.components import ComponentContext, define_component\n"
            "from webcompy.elements import p\n"
            "@define_component('cli-run-hello')\n"
            "def CliRunHello(context: ComponentContext):\n"
            "    return p['Run V2']\n",
        )
        reloaded_asgi = _create_dev_asgi_app()
        captured["v2_html"] = asyncio.run(_fetch_root(reloaded_asgi))

    monkeypatch.setattr("webcompy_cli._server._run_single_file_reloader", fake_reloader)
    monkeypatch.setattr(sys, "argv", ["webcompy", "run", str(script), "--port", "9005"])
    prev_env = os.environ.get(_DEV_SERVER_ARGS_ENV)
    run_script_server()

    assert captured["target"] == "webcompy_cli._server:_create_dev_asgi_app"
    assert captured["port"] == 9005
    assert captured["locked_port"] == 9005
    assert captured["watch_file"] == script.resolve()
    assert "Run V1" in captured["v1_html"]
    assert "Run V2" in captured["v2_html"]
    assert "sys_path_prepend" in captured["v2_html"]
    assert not captured["staging_root"].exists()
    assert os.environ.get(_DEV_SERVER_ARGS_ENV) == prev_env

    no_reload_captured: dict[str, Any] = {}

    def fake_no_reload(app_or_target: Any, **kwargs: Any) -> None:
        no_reload_captured["target"] = app_or_target
        no_reload_captured["kwargs"] = kwargs

    monkeypatch.setattr("webcompy_cli._server.uvicorn.run", fake_no_reload)
    monkeypatch.setattr(sys, "argv", ["webcompy", "run", str(script), "--no-reload"])
    run_script_server()
    assert no_reload_captured["kwargs"]["reload"] is False
    assert no_reload_captured["kwargs"]["port"] == 9999


def test_single_file_reloader_ignores_sibling_py_and_detects_target_edit(tmp_path: Path) -> None:
    target = _write(tmp_path / "target.py", "x = 1\n")
    sibling = _write(tmp_path / "sibling.py", "y = 1\n")
    reloader = _create_single_file_reloader(
        config=type("_Cfg", (), {"reload_delay": 0.0})(),
        target=lambda sockets=None: None,
        sockets=[],
        watch_file=target,
    )
    reloader.pause = lambda: None

    assert reloader.should_restart() is None

    _write(sibling, "y = 22222\n")
    assert reloader.should_restart() is None

    _write(target, "x = 22222\n")
    assert reloader.should_restart() == [target]
    assert reloader.should_restart() is None


def test_generate_rejects_empty_target_and_type_mismatched_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.chdir(tmp_path)
    script = _write(
        tmp_path / "app.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('cli-out-mismatch')\n"
        "def CliOutMismatch(context: ComponentContext):\n"
        "    return p['OK']\n",
    )
    existing_dir = tmp_path / "out_dir"
    existing_dir.mkdir()
    existing_file = _write(tmp_path / "dist_file", "keep")

    monkeypatch.setattr(sys, "argv", ["webcompy", "generate", ""])
    with pytest.raises(WebComPyCliException, match="must not be empty"):
        asyncio.run(generate_static_site())

    monkeypatch.setattr(sys, "argv", ["webcompy", "generate", str(script), "--single-file", "--out", str(existing_dir)])
    with pytest.raises(WebComPyCliException, match="existing directory"):
        asyncio.run(generate_static_site())

    monkeypatch.setattr(sys, "argv", ["webcompy", "generate", str(script), "--dist", str(existing_file)])
    with pytest.raises(WebComPyCliException, match="existing file"):
        asyncio.run(generate_static_site())
    assert existing_file.read_text(encoding="utf-8") == "keep"


def test_run_script_server_eager_validation_cleans_up(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bad_script = _write(tmp_path / "bad.py", "x = 1\n")
    called = False

    def fail_if_called(*args: Any, **kwargs: Any) -> None:
        nonlocal called
        called = True

    monkeypatch.setattr("webcompy_cli._server.uvicorn.run", fail_if_called)
    monkeypatch.setattr(sys, "argv", ["webcompy", "run", str(bad_script)])
    with pytest.raises(WebComPyCliException):
        run_script_server()
    assert called is False
