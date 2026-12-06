from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from webcompy.exception import WebComPyException
from webcompy_cli._argparser import get_params
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._prebuild import prebuild_app, run_prebuild
from webcompy_cli._pyodide_lock import get_pyodide_version
from webcompy_cli._server import run_server
from webcompy_server import WEBCOMPY_PREBUILT_DIR_ENV, PrebuildManifest, create_prebuilt_asgi_app
from webcompy_server._html import PYSCRIPT_VERSION

REPO_ROOT = Path(__file__).resolve().parent.parent


def _write_cli_project(root: Path, *, with_resources: bool = True, with_static_route: bool = True) -> tuple[Path, str]:
    pkg = root / "my_cli_app"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    lock_cache = (
        pkg / ".webcompy_modules" / "pyodide-lock" / f"pyodide-lock-{get_pyodide_version(PYSCRIPT_VERSION)}.json"
    )
    lock_cache.parent.mkdir(parents=True, exist_ok=True)
    lock_cache.write_text('{"packages": {}}', encoding="utf-8")
    (pkg / "static").mkdir(exist_ok=True)
    (pkg / "static" / "app.css").write_text("body{color:black;}", encoding="utf-8")
    if with_resources:
        (pkg / "content").mkdir(exist_ok=True)
        (pkg / "content" / "hello.txt").write_text("from-embedded-resource", encoding="utf-8")

    static_route_code = (
        '    static_routes=lambda: [StaticRoute("/llms.txt", lambda: "# CLI LLMs\\n")],\n' if with_static_route else ""
    )
    (pkg / "app.py").write_text(
        "from __future__ import annotations\n"
        "from webcompy import load_text\n"
        "from webcompy.app import WebComPyApp, WebComPyAppConfig\n"
        "from webcompy.components import define_component\n"
        "from webcompy.elements import html\n"
        "from webcompy.router import Router, RouterView\n\n"
        "@define_component()\n"
        "def HomeView(_ctx):\n"
        "    return html.DIV({}, 'Home')\n\n"
        "@define_component()\n"
        "async def ResView(_ctx):\n"
        "    txt = await load_text('content/hello.txt')\n"
        "    return html.DIV({}, f'Loaded:{txt}')\n\n"
        "@define_component()\n"
        "def CliShell(_ctx):\n"
        "    return html.DIV({}, RouterView())\n\n"
        "router = Router(\n"
        "    {'path': '/', 'component': HomeView},\n"
        "    {'path': '/res', 'component': ResView},\n"
        "    mode='history',\n"
        "    preload=False,\n"
        ")\n"
        "app = WebComPyApp(root_component=CliShell, router=router, config=WebComPyAppConfig())\n",
        encoding="utf-8",
    )
    (root / "my_cfg.py").write_text(
        "import my_cli_app.app as app_module\n"
        "from webcompy_cli.config import StaticRoute, WebComPyBuildConfig\n"
        "config = WebComPyBuildConfig(\n"
        "    app_module,\n"
        "    dependencies=[],\n"
        "    serve_all_deps=False,\n"
        f"{static_route_code}"
        ")\n",
        encoding="utf-8",
    )
    return root, "my_cfg"


class TestArgparserPrebuildAndStartPrebuilt:
    def test_prebuild_flags_parsing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "webcompy",
                "prebuild",
                "--config",
                "my_cfg",
                "--out",
                "build-out",
                "--prerender",
                "static",
                "--emit-python",
                "src/webcompy_prebuilt.py",
                "--no-embed-resources",
                "--wheel-mode",
                "split",
            ],
        )
        cmd, args = get_params()
        assert cmd == "prebuild"
        assert args["config"] == "my_cfg"
        assert args["out"] == "build-out"
        assert args["prerender"] == "static"
        assert args["emit_python"] == "src/webcompy_prebuilt.py"
        assert args["embed_resources"] is False
        assert args["wheel_mode"] == "split"

    def test_prebuild_embed_flag_without_emit_python_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(sys, "argv", ["webcompy", "prebuild", "--no-embed-resources"])
        with pytest.raises(SystemExit) as exc:
            get_params()
        assert exc.value.code != 0

        monkeypatch.setattr(sys, "argv", ["webcompy", "prebuild", "--embed-resources"])
        with pytest.raises(SystemExit) as exc2:
            get_params()
        assert exc2.value.code != 0

    @pytest.mark.parametrize(
        "bad_flags",
        [
            ["--dev"],
            ["--serve-all-deps"],
            ["--no-serve-all-deps"],
            ["--wasm-serving", "local"],
            ["--runtime-serving", "local"],
            ["--standalone"],
            ["--no-standalone"],
            ["--wheel-mode", "split"],
        ],
    )
    def test_start_prebuilt_mutual_exclusions_in_argparser(
        self, monkeypatch: pytest.MonkeyPatch, bad_flags: list[str]
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["webcompy", "start", "--prebuilt", *bad_flags])
        with pytest.raises(SystemExit) as exc:
            get_params()
        assert exc.value.code != 0

    def test_start_prebuilt_optional_dir_and_no_serve_assets(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(sys, "argv", ["webcompy", "start", "--prebuilt", "--no-serve-assets"])
        cmd, args = get_params()
        assert cmd == "start"
        assert args["prebuilt"] == ""
        assert args["no_serve_assets"] is True

        monkeypatch.setattr(sys, "argv", ["webcompy", "start", "--prebuilt", "custom/dir"])
        cmd2, args2 = get_params()
        assert cmd2 == "start"
        assert args2["prebuilt"] == "custom/dir"
        assert args2["no_serve_assets"] is False


class TestEmitPythonAndRunPrebuild:
    @pytest.mark.asyncio
    async def test_cli_prebuild_emit_python_ruff_pyright_and_zero_fs_runtime(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        root, cfg_name = _write_cli_project(tmp_path)
        monkeypatch.chdir(root)
        monkeypatch.syspath_prepend(str(root))

        try:
            emit_rel = Path("generated/webcompy_prebuilt.py")
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "webcompy",
                    "prebuild",
                    "--config",
                    cfg_name,
                    "--out",
                    "rel-out",
                    "--prerender",
                    "static",
                    "--emit-python",
                    str(emit_rel),
                ],
                cwd=str(root),
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, proc.stderr or proc.stdout

            out_dir = root / "rel-out"
            assert (out_dir / ".gitignore").read_text(encoding="utf-8") == "*\n"
            assert (out_dir / "prebuild.json").is_file()
            assert (out_dir / "public" / "index.html").is_file()
            assert (out_dir / "public" / "res" / "index.html").is_file()

            emit_file = root / emit_rel
            assert emit_file.is_file()

            ruff_res = subprocess.run(
                ["uv", "run", "ruff", "check", str(emit_file)],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            assert ruff_res.returncode == 0, ruff_res.stdout + ruff_res.stderr

            pyright_res = subprocess.run(
                ["uv", "run", "pyright", str(emit_file)],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            assert pyright_res.returncode == 0, pyright_res.stdout + pyright_res.stderr

            spec = importlib.util.spec_from_file_location("generated_prebuilt_mod", emit_file)
            assert spec is not None and spec.loader is not None
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            assert mod.__all__ == ["PREBUILD"]
            prebuild_obj = mod.PREBUILD
            assert isinstance(prebuild_obj, PrebuildManifest)
            assert prebuild_obj.prebuilt_dir is None
            assert prebuild_obj.embedded_resources is not None
            assert prebuild_obj.embedded_resources["content/hello.txt"] == b"from-embedded-resource"

            # Re-enable runtime SSR mode via modified manifest copy & delete disk resource to verify zero-FS SSR
            import dataclasses

            ssr_manifest = dataclasses.replace(prebuild_obj, ssr_enabled=True)
            (root / "my_cli_app" / "content" / "hello.txt").unlink()
            import my_cli_app.app as app_mod

            asgi = create_prebuilt_asgi_app(app_mod.app, ssr_manifest, serve_assets=False)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=asgi), base_url="http://test") as client:
                r_res = await client.get("/res")
            assert r_res.status_code == 200
            assert "Loaded:from-embedded-resource" in r_res.text
        finally:
            for k in [name for name in sys.modules if name in ("my_cli_app", "my_cli_app.app", "my_cfg")]:
                sys.modules.pop(k, None)

    def test_emit_python_without_resources_or_static_routes_passes_ruff_and_pyright(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        root, cfg_name = _write_cli_project(tmp_path, with_resources=False, with_static_route=False)
        monkeypatch.chdir(root)
        monkeypatch.syspath_prepend(str(root))
        try:
            emit_file = root / "webcompy_prebuilt_empty.py"
            run_prebuild(
                {
                    "config": cfg_name,
                    "out": "out-empty",
                    "emit_python": str(emit_file),
                    "embed_resources": False,
                }
            )
            mod_text = emit_file.read_text(encoding="utf-8")
            assert "embedded_resources=None" in mod_text
            assert "import base64" not in mod_text
            assert "PrebuildStaticRouteMeta" not in mod_text

            ruff_res = subprocess.run(
                ["uv", "run", "ruff", "check", str(emit_file)],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            assert ruff_res.returncode == 0, ruff_res.stdout + ruff_res.stderr

            pyright_res = subprocess.run(
                ["uv", "run", "pyright", str(emit_file)],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            assert pyright_res.returncode == 0, pyright_res.stdout + pyright_res.stderr
        finally:
            for k in [name for name in sys.modules if name in ("my_cli_app", "my_cli_app.app", "my_cfg")]:
                sys.modules.pop(k, None)

    def test_emit_python_rejects_inside_app_package_and_warns_on_large_resources(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        root, cfg_name = _write_cli_project(tmp_path)
        big_dir = root / "my_cli_app" / "content"
        (big_dir / "single_big.txt").write_text("x" * (257 * 1024), encoding="utf-8")
        for idx in range(4):
            (big_dir / f"chunk_{idx}.txt").write_text("y" * (220 * 1024), encoding="utf-8")

        monkeypatch.chdir(root)
        monkeypatch.syspath_prepend(str(root))
        try:
            with pytest.raises(WebComPyCliException, match="inside app_package_path"):
                run_prebuild(
                    {
                        "config": cfg_name,
                        "out": "out-bad",
                        "emit_python": "my_cli_app/webcompy_prebuilt.py",
                    }
                )
            assert not (root / "my_cli_app" / "webcompy_prebuilt.py").exists()

            emit_ok = root / "webcompy_prebuilt_big.py"
            run_prebuild(
                {
                    "config": cfg_name,
                    "out": "out-big",
                    "emit_python": str(emit_ok),
                    "embed_resources": True,
                }
            )
            captured = capsys.readouterr()
            assert "exceeds 262144 bytes" in captured.err
            assert "exceed 1048576 bytes" in captured.err
            assert emit_ok.is_file()
        finally:
            for k in [name for name in sys.modules if name in ("my_cli_app", "my_cli_app.app", "my_cfg")]:
                sys.modules.pop(k, None)

    def test_run_prebuild_rejects_embed_flag_without_emit_python(self) -> None:
        with pytest.raises(WebComPyCliException, match="--emit-python"):
            run_prebuild({"embed_resources": False, "emit_python": None})


class TestRunServerPrebuilt:
    def test_run_server_with_prebuilt_resolves_explicit_env_and_default_without_build(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        root, cfg_name = _write_cli_project(tmp_path, with_resources=False, with_static_route=False)
        monkeypatch.chdir(root)
        monkeypatch.syspath_prepend(str(root))
        try:
            cfg_mod = importlib.import_module(cfg_name)
            build_config = cfg_mod.config
            default_dir = prebuild_app(build_config.app, build_config)

            launched_apps = []

            def _fake_uvicorn(asgi_app, **_kwargs):
                launched_apps.append(asgi_app)

            with (
                patch("webcompy_cli._server.discover_config", return_value=build_config),
                patch("webcompy_cli._server.resolve_build_artifacts") as mock_resolve,
                patch("webcompy_cli._server.uvicorn.run", side_effect=_fake_uvicorn),
            ):
                # 1) Explicit path via --prebuilt custom
                monkeypatch.delenv(WEBCOMPY_PREBUILT_DIR_ENV, raising=False)
                with patch(
                    "webcompy_cli._server.get_params",
                    return_value=("start", {"prebuilt": str(default_dir), "no_serve_assets": True}),
                ):
                    run_server()

                # 2) --prebuilt with WEBCOMPY_PREBUILT_DIR env
                monkeypatch.setenv(WEBCOMPY_PREBUILT_DIR_ENV, str(default_dir))
                with patch(
                    "webcompy_cli._server.get_params",
                    return_value=("start", {"prebuilt": "", "no_serve_assets": False}),
                ):
                    run_server()

                # 3) --prebuilt falling back to build_config.prebuild_dir
                monkeypatch.delenv(WEBCOMPY_PREBUILT_DIR_ENV, raising=False)
                with patch(
                    "webcompy_cli._server.get_params",
                    return_value=("start", {"prebuilt": "", "no_serve_assets": False}),
                ):
                    run_server()

            mock_resolve.assert_not_called()
            assert len(launched_apps) == 3

            # 4) Mutual exclusion guard inside run_server
            with (
                patch("webcompy_cli._server.discover_config", return_value=build_config),
                patch("webcompy_cli._server.get_params", return_value=("start", {"prebuilt": "", "dev": True})),
                pytest.raises(WebComPyException, match="--dev"),
            ):
                run_server()
        finally:
            for k in [name for name in sys.modules if name in ("my_cli_app", "my_cli_app.app", "my_cfg")]:
                sys.modules.pop(k, None)
