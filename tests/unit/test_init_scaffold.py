# browser-dualrun: skip
"""Unit tests for three-layer ``webcompy init`` scaffolding and hybrid wizard."""

from __future__ import annotations

import ast
import importlib
import importlib.util
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from webcompy.app import WebComPyApp
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._init_project import init_project, run_init_cli
from webcompy_cli._init_prompt import PromptOption
from webcompy_cli._init_scaffold import (
    AUTHORING_STYLE_OPTIONS,
    PYODIDE_SERVING_OPTIONS,
    AuthoringStyle,
    BoilerplateLevel,
    InitOptions,
    allowed_pyodide_servings,
    allowed_routers,
    build_scaffold_plan,
    default_pyodide_serving_for,
    default_router_for,
    format_completion_summary,
    format_reproduce_command,
    is_pwa_allowed,
    validate_init_options,
)
from webcompy_cli._workers import _validate_entrypoint_source
from webcompy_cli.config import WebComPyBuildConfig
from webcompy_testing import render_app_html

if TYPE_CHECKING:
    from webcompy_cli._init_scaffold import DeployMode, PyodideServing, RouterMode


def _clear_app_modules(monkeypatch: pytest.MonkeyPatch, *extra_names: str) -> None:
    targets = set(extra_names)
    for mod_name in list(sys.modules):
        if mod_name == "app" or mod_name.startswith("app.") or mod_name in targets:
            monkeypatch.delitem(sys.modules, mod_name, raising=False)


def _load_config_module(project_dir: Path, monkeypatch: pytest.MonkeyPatch, module_name: str = "_test_scaffold_cfg"):
    _clear_app_modules(monkeypatch, module_name)
    monkeypatch.syspath_prepend(str(project_dir))
    importlib.invalidate_caches()
    spec = importlib.util.spec_from_file_location(module_name, project_dir / "webcompy_config.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _has_import_from(tree: ast.AST, module: str, name: str | None = None) -> bool:
    return any(
        isinstance(node, ast.ImportFrom)
        and node.module == module
        and (name is None or any(alias.name == name for alias in node.names))
        for node in ast.walk(tree)
    )


def _uppercase_raw_calls(tree: ast.AST) -> list[str]:
    hits: list[str] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id in {"html", "raw"}
            and node.attr.isupper()
        ):
            hits.append(f"{node.value.id}.{node.attr}:{node.lineno}")
    return hits


def _base_args(**overrides: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "directory": None,
        "style": None,
        "boilerplate": None,
        "mode": None,
        "pyodide_serving": None,
        "router": None,
        "pwa": None,
        "worker": None,
        "pyproject": None,
        "port": None,
        "yes": False,
        "force": False,
    }
    args.update(overrides)
    return args


class _ScriptedBackend:
    def __init__(
        self,
        *,
        is_tty: bool = True,
        supports_ansi: bool = True,
        text_answers: Sequence[str] = (),
        select_answers: Sequence[str] = (),
        multiselect_answers: Sequence[list[str]] = (),
        confirm_answers: Sequence[bool] = (),
        raise_interrupt_on: str | None = None,
    ) -> None:
        self._is_tty = is_tty
        self._supports_ansi = supports_ansi
        self._text = iter(text_answers)
        self._select = iter(select_answers)
        self._multiselect = iter(multiselect_answers)
        self._confirm = iter(confirm_answers)
        self._raise_interrupt_on = raise_interrupt_on
        self.calls: list[tuple[str, str, tuple[str, ...], int]] = []
        self.confirm_calls: list[str] = []
        self.multiselect_options: list[tuple[str, ...]] = []
        self.style_labels: list[str] = []

    @property
    def is_tty(self) -> bool:
        return self._is_tty

    @property
    def supports_ansi(self) -> bool:
        return self._supports_ansi

    def select(self, prompt: str, options: Sequence[PromptOption], default_index: int = 0) -> str:
        if self._raise_interrupt_on == prompt:
            raise KeyboardInterrupt
        values = tuple(opt.value for opt in options)
        self.calls.append(("select", prompt, values, default_index))
        if "style" in prompt.lower():
            self.style_labels = [opt.label for opt in options]
        try:
            return next(self._select)
        except StopIteration:
            return options[default_index].value

    def multiselect(self, prompt: str, options: Sequence[PromptOption], defaults: Sequence[str] = ()) -> list[str]:
        if self._raise_interrupt_on == prompt:
            raise KeyboardInterrupt
        values = tuple(opt.value for opt in options)
        self.calls.append(("multiselect", prompt, values, -1))
        self.multiselect_options.append(values)
        try:
            return next(self._multiselect)
        except StopIteration:
            return list(defaults)

    def text(self, prompt: str, default: str = "") -> str:
        if self._raise_interrupt_on == prompt:
            raise KeyboardInterrupt
        self.calls.append(("text", prompt, (), -1))
        try:
            return next(self._text)
        except StopIteration:
            return default

    def confirm(self, prompt: str, default: bool = False) -> bool:
        if self._raise_interrupt_on == prompt:
            raise KeyboardInterrupt
        self.confirm_calls.append(prompt)
        try:
            return next(self._confirm)
        except StopIteration:
            return default


def test_authoring_style_order_and_neutral_labels() -> None:
    assert [opt.value for opt in AUTHORING_STYLE_OPTIONS] == ["elements", "reactive-view", "flow"]
    assert [opt.label for opt in AUTHORING_STYLE_OPTIONS] == ["Elements", "Reactive View", "Flow UI"]
    for opt in AUTHORING_STYLE_OPTIONS:
        assert "recommended" not in opt.label.lower()
        assert "recommended" not in opt.hint.lower()
        assert "recommended" not in opt.detail.lower()
        assert opt.hint
        assert opt.detail
    local_opt = next(opt for opt in PYODIDE_SERVING_OPTIONS if opt.value == "local")
    assert "recommended" in local_opt.label.lower()


def test_single_source_constraints_and_defaults() -> None:
    assert allowed_pyodide_servings("ssg") == ("local", "cdn")
    assert allowed_pyodide_servings("ssr") == ("local", "cdn")
    assert allowed_pyodide_servings("single-file") == ("cdn",)

    assert allowed_routers("ssg") == ("history", "hash", "none")
    assert allowed_routers("ssr") == ("history", "hash", "none")
    assert allowed_routers("single-file") == ("hash", "none")

    assert is_pwa_allowed("ssg") is True
    assert is_pwa_allowed("ssr") is True
    assert is_pwa_allowed("single-file") is False

    assert default_pyodide_serving_for("ssg") == "local"
    assert default_pyodide_serving_for("ssr") == "local"
    assert default_pyodide_serving_for("single-file") == "cdn"

    assert default_router_for("ssg", "minimal") == "none"
    assert default_router_for("ssg", "standard") == "history"
    assert default_router_for("ssg", "showcase") == "history"
    assert default_router_for("ssr", "minimal") == "none"
    assert default_router_for("ssr", "standard") == "history"
    assert default_router_for("single-file", "minimal") == "none"
    assert default_router_for("single-file", "standard") == "none"
    assert default_router_for("single-file", "showcase") == "hash"


@pytest.mark.parametrize(
    ("options", "expected_fragment"),
    [
        (InitOptions(mode="single-file", pyodide_serving="local", router="none"), "pyodide-serving"),
        (InitOptions(mode="single-file", pyodide_serving="cdn", router="history"), "router"),
        (InitOptions(mode="single-file", pyodide_serving="cdn", router="none", pwa=True), "pwa"),
        (InitOptions(port=0), "port"),
        (InitOptions(port=70000), "port"),
    ],
)
def test_validate_init_options_rejects_incompatibilities(options: InitOptions, expected_fragment: str) -> None:
    with pytest.raises(WebComPyCliException, match=expected_fragment):
        validate_init_options(options)


@pytest.mark.parametrize("style", ["elements", "reactive-view", "flow"])
@pytest.mark.parametrize("boilerplate", ["minimal", "standard", "showcase"])
def test_all_nine_style_boilerplate_combinations_build_and_render(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    style: AuthoringStyle,
    boilerplate: BoilerplateLevel,
) -> None:
    project_dir = tmp_path / f"{style}_{boilerplate}"
    router: RouterMode = "none" if boilerplate == "minimal" else "history"
    options = InitOptions(
        directory=str(project_dir),
        style=style,
        boilerplate=boilerplate,
        mode="ssg",
        pyodide_serving="local",
        router=router,
    )
    monkeypatch.chdir(tmp_path)
    init_project(options)

    for py_file in sorted(project_dir.rglob("*.py")):
        source = py_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(py_file))
        assert not _uppercase_raw_calls(tree), f"{py_file} has raw uppercase call"
        assert not _has_import_from(tree, "webcompy.elements.raw"), f"{py_file} imports elements.raw"
        if style == "elements":
            assert not _has_import_from(tree, "webcompy.reactive_view"), f"{py_file} imports reactive_view"

    mod = _load_config_module(project_dir, monkeypatch, f"_cfg_{style.replace('-', '_')}_{boilerplate}")
    assert isinstance(mod.config, WebComPyBuildConfig)
    assert mod.config.standalone is True
    assert isinstance(mod.config.app, WebComPyApp)

    html = render_app_html(
        mod.config.app,
        "/",
        app_package_name="app",
        dev_mode=False,
        prerender=True,
        wheel_filename="app-0+sha.00000000.zip",
    )
    assert "<div" in html
    assert 'id="webcompy-app"' in html
    assert "ErrorBoundary caught" not in caplog.text
    if style == "flow" and boilerplate == "showcase":
        for route in ("/metrics", "/form"):
            route_html = render_app_html(
                mod.config.app,
                route,
                app_package_name="app",
                dev_mode=False,
                prerender=True,
                wheel_filename="app-0+sha.00000000.zip",
            )
            assert 'id="webcompy-app"' in route_html
        assert "ErrorBoundary caught" not in caplog.text


@pytest.mark.parametrize(
    ("style", "boilerplate", "router"),
    [
        ("elements", "showcase", "none"),
        ("reactive-view", "showcase", "none"),
        ("flow", "showcase", "none"),
        ("elements", "minimal", "history"),
        ("reactive-view", "minimal", "hash"),
        ("flow", "standard", "hash"),
    ],
)
def test_cross_router_combinations_render(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    style: AuthoringStyle,
    boilerplate: BoilerplateLevel,
    router: RouterMode,
) -> None:
    project_dir = tmp_path / f"{style}_{boilerplate}_{router}"
    options = InitOptions(
        directory=str(project_dir),
        style=style,
        boilerplate=boilerplate,
        mode="ssg",
        pyodide_serving="local",
        router=router,
    )
    init_project(options)
    mod = _load_config_module(project_dir, monkeypatch, f"_cfg_xr_{style.replace('-', '_')}_{boilerplate}_{router}")
    html = render_app_html(
        mod.config.app,
        "/",
        app_package_name="app",
        dev_mode=False,
        prerender=True,
        wheel_filename="app-0+sha.00000000.zip",
    )
    assert 'id="webcompy-app"' in html


@pytest.mark.parametrize(
    ("mode", "serving", "expected_standalone", "expected_single_file", "expected_prerender"),
    [
        ("ssg", "local", True, False, "none"),
        ("ssg", "cdn", False, False, "none"),
        ("ssr", "local", True, False, "static"),
        ("ssr", "cdn", False, False, "static"),
        ("single-file", "cdn", False, True, "none"),
    ],
)
def test_generated_config_defaults_leave_class_default_unchanged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: DeployMode,
    serving: PyodideServing,
    expected_standalone: bool,
    expected_single_file: bool,
    expected_prerender: str,
) -> None:
    project_dir = tmp_path / f"{mode}_{serving}"
    router: RouterMode = "none" if mode == "single-file" else "history"
    init_project(
        InitOptions(
            directory=str(project_dir),
            style="elements",
            boilerplate="standard",
            mode=mode,
            pyodide_serving=serving,
            router=router,
            port=9090,
        )
    )
    mod = _load_config_module(project_dir, monkeypatch, f"_cfg_mode_{mode.replace('-', '_')}_{serving}")
    assert mod.config.standalone is expected_standalone
    assert mod.config.single_file is expected_single_file
    assert mod.config.prerender == expected_prerender
    assert mod.config.server.port == 9090

    plain = WebComPyBuildConfig(mod.app_module)
    assert plain.standalone is False


def test_worker_pwa_pyproject_wiring_validates_cleanly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project_dir = tmp_path / "full_featured"
    init_project(
        InitOptions(
            directory=str(project_dir),
            style="flow",
            boilerplate="standard",
            mode="ssg",
            pyodide_serving="local",
            router="history",
            pwa=True,
            worker=True,
            pyproject=True,
        )
    )
    worker_file = project_dir / "app" / "workers" / "compute.py"
    assert worker_file.is_file()
    _validate_entrypoint_source("app.workers.compute", project_dir / "app", attr="worker")
    worker_src = worker_file.read_text(encoding="utf-8")
    assert "Procedure(" in worker_src
    assert "@worker.bind(" in worker_src
    assert "run_worker(" not in worker_src

    mod = _load_config_module(project_dir, monkeypatch, "_cfg_full_featured")
    assert mod.config.pwa.enabled is True
    mod.config.pwa.validate(app_package_path=mod.config.app_package_path, static_files_dir=mod.config.static_files_dir)
    assert "compute" in mod.config.workers
    assert "compute" in mod.config.app.workers

    pyproject_data = tomllib.loads((project_dir / "pyproject.toml").read_text(encoding="utf-8"))
    deps = pyproject_data["project"]["dependencies"]
    assert any("webcompy-cli" in dep for dep in deps)
    assert pyproject_data["project"]["optional-dependencies"]["browser"] == []


def test_hybrid_wizard_skips_flags_and_filters_single_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    backend = _ScriptedBackend(
        select_answers=["elements", "standard", "none"],
        multiselect_answers=[["worker"]],
    )
    run_init_cli(_base_args(directory="sf-app", mode="single-file"), backend=backend)

    call_prompts = [prompt for _kind, prompt, _vals, _idx in backend.calls]
    assert not any("directory" in p.lower() for p in call_prompts)
    assert not any("deployment" in p.lower() for p in call_prompts)
    assert not any("pyodide" in p.lower() for p in call_prompts)
    assert backend.style_labels == ["Elements", "Reactive View", "Flow UI"]

    router_call = next(c for c in backend.calls if "routing" in c[1].lower() or "router" in c[1].lower())
    assert "history" not in router_call[2]
    assert "hash" in router_call[2] and "none" in router_call[2]

    assert backend.multiselect_options
    assert "pwa" not in backend.multiselect_options[0]
    assert "worker" in backend.multiselect_options[0]
    assert "pyproject" in backend.multiselect_options[0]

    captured = capsys.readouterr().out
    assert "Next steps" in captured
    assert "webcompy generate --single-file" in captured
    assert "webcompy init sf-app" in captured


def test_hybrid_wizard_hides_pyproject_when_existing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "existing-proj"
    target.mkdir()
    existing = target / "pyproject.toml"
    original_content = '[project]\nname = "keep-me"\nversion = "1.0.0"\n'
    existing.write_text(original_content, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    backend = _ScriptedBackend(
        select_answers=["elements", "minimal", "ssg", "local", "none"],
        multiselect_answers=[[]],
    )
    run_init_cli(_base_args(directory="existing-proj"), backend=backend)
    assert backend.multiselect_options
    assert "pyproject" not in backend.multiselect_options[0]
    assert existing.read_text(encoding="utf-8") == original_content


def test_yes_and_force_separation_and_pyproject_protection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "existing"
    target.mkdir()
    (target / "webcompy_config.py").write_text("# old\n", encoding="utf-8")
    pyproject = target / "pyproject.toml"
    original_pyproject = '[project]\nname = "existing"\n'
    pyproject.write_text(original_pyproject, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    non_tty = _ScriptedBackend(is_tty=False, supports_ansi=False)

    with pytest.raises(SystemExit) as exc_no_force:
        run_init_cli(_base_args(directory="existing", yes=True, force=False), backend=non_tty)
    assert exc_no_force.value.code == 1
    assert (target / "webcompy_config.py").read_text(encoding="utf-8") == "# old\n"

    run_init_cli(_base_args(directory="existing", yes=True, force=True), backend=non_tty)
    assert "WebComPyBuildConfig" in (target / "webcompy_config.py").read_text(encoding="utf-8")
    assert pyproject.read_text(encoding="utf-8") == original_pyproject

    run_init_cli(_base_args(directory="existing", yes=True, force=True, pyproject=True), backend=non_tty)
    assert "webcompy-cli" in pyproject.read_text(encoding="utf-8")


def test_non_tty_without_yes_exits_1_and_ctrl_c_exits_130(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    non_tty = _ScriptedBackend(is_tty=False, supports_ansi=False)
    with pytest.raises(SystemExit) as exc_non_tty:
        run_init_cli(_base_args(), backend=non_tty)
    assert exc_non_tty.value.code == 1

    interrupting = _ScriptedBackend(is_tty=True, supports_ansi=True, raise_interrupt_on="Project directory")
    with pytest.raises(SystemExit) as exc_interrupt:
        run_init_cli(_base_args(), backend=interrupting)
    assert exc_interrupt.value.code == 130


def test_reproduce_command_and_completion_summary_include_local_download_note(tmp_path: Path) -> None:
    options = InitOptions(
        directory="my-app",
        style="flow",
        boilerplate="standard",
        mode="ssg",
        pyodide_serving="local",
        router="history",
        worker=True,
        pyproject=True,
    )
    cmd = format_reproduce_command(options)
    assert "webcompy init my-app" in cmd
    assert "--style flow" in cmd
    assert "--boilerplate standard" in cmd
    assert "--mode ssg" in cmd
    assert "--pyodide-serving local" in cmd
    assert "--router history" in cmd
    assert "--worker" in cmd
    assert "--pyproject" in cmd
    assert cmd.endswith("--yes")

    plan = build_scaffold_plan(options, base_dir=tmp_path)
    summary = format_completion_summary(plan)
    assert "cd my-app" in summary
    assert "uv sync" in summary
    assert "webcompy start --dev" in summary
    assert "webcompy generate" in summary
    assert "download" in summary.lower()
    assert cmd in summary

    no_pyproject_cmd = format_reproduce_command(InitOptions(pyproject=False))
    assert "--no-pyproject" in no_pyproject_cmd
    assert "--pyproject" not in no_pyproject_cmd
