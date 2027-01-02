# browser-dualrun: skip
"""Acceptance tests for the `webcompy` console script and interactive `init` CLI."""

from __future__ import annotations

import importlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tomllib
from typing import TYPE_CHECKING

import pytest

from webcompy_cli.config import WebComPyBuildConfig
from webcompy_testing import render_app_html

if TYPE_CHECKING:
    from pathlib import Path


def _run_cli(args: list[str], *, cwd: Path, stdin_text: str | None = None, env_extra: dict[str, str] | None = None):
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", "webcompy", *args],
        cwd=str(cwd),
        input=stdin_text,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def _load_config(project_dir: Path, monkeypatch: pytest.MonkeyPatch, name: str):
    for mod_name in [k for k in sys.modules if k == "app" or k.startswith("app.") or k == name]:
        monkeypatch.delitem(sys.modules, mod_name, raising=False)
    monkeypatch.syspath_prepend(str(project_dir))
    importlib.invalidate_caches()
    spec = importlib.util.spec_from_file_location(name, project_dir / "webcompy_config.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.spec("TEST-CLI-003")
def test_init_scaffolds_project_in_explicit_directory(tmp_path: Path) -> None:
    proc = _run_cli(["init", "my-app", "--yes"], cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr

    project_dir = tmp_path / "my-app"
    assert (project_dir / "__init__.py").is_file()
    assert (project_dir / "app" / "__init__.py").is_file()
    assert (project_dir / "app" / "app.py").is_file()
    assert (project_dir / "app" / "static").is_dir()
    assert not (project_dir / "app" / "bootstrap.py").exists()
    config_text = (project_dir / "webcompy_config.py").read_text(encoding="utf-8")
    assert "from webcompy_cli.config import WebComPyBuildConfig" in config_text


@pytest.mark.spec("TEST-CLI-053")
def test_console_script_and_module_alias_share_prog_names(tmp_path: Path) -> None:
    webcompy_bin = shutil.which("webcompy")
    assert webcompy_bin is not None

    script_help = subprocess.run([webcompy_bin, "--help"], cwd=str(tmp_path), capture_output=True, text=True)
    module_help = _run_cli(["--help"], cwd=tmp_path)
    inspect_help = subprocess.run(
        [webcompy_bin, "inspect", "--help"], cwd=str(tmp_path), capture_output=True, text=True
    )

    assert script_help.returncode == 0
    assert module_help.returncode == 0
    assert inspect_help.returncode == 0
    assert script_help.stdout.startswith("usage: webcompy ")
    assert module_help.stdout.startswith("usage: webcompy ")
    assert inspect_help.stdout.startswith("usage: webcompy inspect")

    app_dir = tmp_path / "cwd_app"
    init_proc = subprocess.run(
        [webcompy_bin, "init", str(app_dir), "--pyodide-serving", "cdn", "--no-pyproject", "--yes"],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
    )
    assert init_proc.returncode == 0, init_proc.stderr
    gen_proc = subprocess.run(
        [webcompy_bin, "generate"],
        cwd=str(app_dir),
        capture_output=True,
        text=True,
    )
    assert gen_proc.returncode == 0, gen_proc.stderr
    assert (app_dir / "app" / "dist" / "index.html").is_file()


@pytest.mark.spec("TEST-CLI-054")
def test_init_rejects_incompatible_single_file_flags_and_protects_files(tmp_path: Path) -> None:
    for bad_flag in (["--pyodide-serving", "local"], ["--router", "history"], ["--pwa"]):
        target = tmp_path / f"bad_{bad_flag[0].lstrip('-')}"
        proc = _run_cli(["init", str(target), "--mode", "single-file", *bad_flag, "--yes"], cwd=tmp_path)
        assert proc.returncode == 1
        assert not target.exists()

    existing = tmp_path / "existing"
    existing.mkdir()
    (existing / "webcompy_config.py").write_text("# keep\n", encoding="utf-8")
    pyproject = existing / "pyproject.toml"
    original_pyproject = '[project]\nname = "keep"\n'
    pyproject.write_text(original_pyproject, encoding="utf-8")

    refused = _run_cli(["init", "existing", "--yes"], cwd=tmp_path)
    assert refused.returncode == 1
    assert (existing / "webcompy_config.py").read_text(encoding="utf-8") == "# keep\n"

    overwritten = _run_cli(["init", "existing", "--yes", "--force"], cwd=tmp_path)
    assert overwritten.returncode == 0
    assert "WebComPyBuildConfig" in (existing / "webcompy_config.py").read_text(encoding="utf-8")
    assert pyproject.read_text(encoding="utf-8") == original_pyproject


@pytest.mark.spec("TEST-CLI-055")
def test_init_non_tty_without_yes_fails_closed(tmp_path: Path) -> None:
    proc = _run_cli(["init"], cwd=tmp_path, stdin_text="")
    assert proc.returncode == 1
    assert "--yes" in proc.stderr or "--yes" in proc.stdout


@pytest.mark.spec("TEST-CLI-056")
def test_init_three_layer_local_defaults_and_optional_wiring(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for style in ("elements", "reactive-view", "flow"):
        for boilerplate in ("minimal", "standard", "showcase"):
            name = f"p_{style}_{boilerplate}".replace("-", "_")
            proc = _run_cli(
                ["init", name, "--style", style, "--boilerplate", boilerplate, "--mode", "ssg", "--yes"],
                cwd=tmp_path,
            )
            assert proc.returncode == 0, proc.stderr
            mod = _load_config(tmp_path / name, monkeypatch, f"_acc_cfg_{name}")
            assert mod.config.standalone is True
            html = render_app_html(
                mod.config.app,
                "/",
                app_package_name="app",
                dev_mode=False,
                prerender=True,
                wheel_filename="app-0+sha.00000000.zip",
            )
            assert 'id="webcompy-app"' in html

    featured = tmp_path / "featured"
    proc = _run_cli(
        [
            "init",
            "featured",
            "--style",
            "flow",
            "--boilerplate",
            "standard",
            "--worker",
            "--pwa",
            "--pyproject",
            "--yes",
        ],
        cwd=tmp_path,
    )
    assert proc.returncode == 0, proc.stderr
    fmod = _load_config(featured, monkeypatch, "_acc_cfg_featured")
    assert fmod.config.standalone is True
    assert WebComPyBuildConfig(fmod.app_module).standalone is False
    fmod.config.pwa.validate(
        app_package_path=fmod.config.app_package_path, static_files_dir=fmod.config.static_files_dir
    )
    assert "compute" in fmod.config.workers
    assert "compute" in fmod.config.app.workers
    pyproject_data = tomllib.loads((featured / "pyproject.toml").read_text(encoding="utf-8"))
    assert any("webcompy-cli" in dep for dep in pyproject_data["project"]["dependencies"])
    assert pyproject_data["project"]["optional-dependencies"]["browser"] == []
