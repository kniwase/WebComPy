# browser-dualrun: skip
"""Unit tests for single-script PEP 723 parsing, staging, and entrypoint resolution."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._script_runner import (
    SCRIPT_PACKAGE_NAME,
    Pep723Config,
    Pep723Metadata,
    cleanup_script_staging,
    create_script_staging,
    load_staged_build_config,
    parse_pep723_metadata,
    parse_script_target,
    refresh_script_staging,
    resolve_script_cache_dir,
    resolve_script_dependencies,
    resolve_script_output_target,
    validate_safe_dist_dir,
)
from webcompy_testing import render_app_html


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _render(app) -> str:
    return render_app_html(
        app,
        "/",
        app_package_name=SCRIPT_PACKAGE_NAME,
        dev_mode=False,
        prerender=True,
        wheel_filename="app-0+sha.00000000.zip",
    )


def _clear_staged_modules() -> None:
    for name in [k for k in sys.modules if k == SCRIPT_PACKAGE_NAME or k.startswith(f"{SCRIPT_PACKAGE_NAME}.")]:
        sys.modules.pop(name, None)


def test_parse_script_target_posix_and_attr(tmp_path: Path) -> None:
    script = _write(tmp_path / "app.py", "x = 1\n")
    path, attr = parse_script_target(str(script))
    assert path == script.resolve()
    assert attr is None

    path2, attr2 = parse_script_target(f"{script}:Dashboard")
    assert path2 == script.resolve()
    assert attr2 == "Dashboard"


def test_parse_script_target_windows_drive_letter_not_split(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Path, "exists", lambda self: True)
    monkeypatch.setattr(Path, "is_file", lambda self: True)
    monkeypatch.setattr(Path, "resolve", lambda self: self)

    raw_no_attr = r"C:\work\app.py"
    path, attr = parse_script_target(raw_no_attr)
    assert str(path) == raw_no_attr
    assert attr is None

    raw_with_attr = r"C:\work\app.py:MyApp"
    path2, attr2 = parse_script_target(raw_with_attr)
    assert str(path2) == raw_no_attr
    assert attr2 == "MyApp"


@pytest.mark.parametrize("suffix", [".txt", ".md", ""])
def test_parse_script_target_rejects_invalid_targets(tmp_path: Path, suffix: str) -> None:
    bad_file = _write(tmp_path / f"notes{suffix}", "hello\n")
    with pytest.raises(WebComPyCliException):
        parse_script_target(str(bad_file))

    with pytest.raises(WebComPyCliException):
        parse_script_target(str(tmp_path / "missing.py"))

    with pytest.raises(WebComPyCliException):
        parse_script_target(str(tmp_path))

    valid_script = _write(tmp_path / "valid.py", "x = 1\n")
    with pytest.raises(WebComPyCliException):
        parse_script_target(f"{valid_script}:")

    with pytest.raises(WebComPyCliException):
        parse_script_target(f"{valid_script}:not-an-ident")


def test_parse_pep723_metadata_valid_all_nine_keys(tmp_path: Path) -> None:
    script = tmp_path / "report.py"
    source = (
        "# /// script\n"
        '# dependencies = ["webcompy", "numpy>=1.26", "httpx"]\n'
        "#\n"
        "# [tool.webcompy]\n"
        '# dist = "public"\n'
        "# single_file = true\n"
        "# port = 9001\n"
        "# serve_all_deps = false\n"
        '# wasm_serving = "local"\n'
        '# runtime_serving = "cdn"\n'
        "# standalone = false\n"
        '# wheel_mode = "split"\n'
        "# ///\n"
    )
    meta = parse_pep723_metadata(source, script)
    assert meta.dependencies == ("webcompy", "numpy>=1.26", "httpx")
    assert meta.config.dist == "public"
    assert meta.config.out is None
    assert meta.config.single_file is True
    assert meta.config.port == 9001
    assert meta.config.serve_all_deps is False
    assert meta.config.wasm_serving == "local"
    assert meta.config.runtime_serving == "cdn"
    assert meta.config.standalone is False
    assert meta.config.wheel_mode == "split"


def test_parse_pep723_metadata_out_key_and_non_script_ignored(tmp_path: Path) -> None:
    script = tmp_path / "app.py"
    source = (
        "# /// other\n"
        "# foo = 'bar'\n"
        "# ///\n"
        "\n"
        "# /// script\n"
        '# dependencies = ["pandas"]\n'
        "#\n"
        "# [tool.webcompy]\n"
        '# out = "report.html"\n'
        "# single_file = true\n"
        "# ///"
    )
    meta = parse_pep723_metadata(source, script)
    assert meta.dependencies == ("pandas",)
    assert meta.config.out == "report.html"
    assert meta.config.single_file is True


def test_parse_pep723_metadata_empty_when_absent(tmp_path: Path) -> None:
    meta = parse_pep723_metadata("print('hi')\n", tmp_path / "plain.py")
    assert meta == Pep723Metadata()


@pytest.mark.parametrize(
    "source",
    [
        "# /// script\n# dependencies = []\n# ///\n# /// script\n# dependencies = []\n# ///\n",
        "# /// script\n# [broken\n# ///\n",
        '# /// script\n# dependencies = "numpy"\n# ///\n',
        "# /// script\n# dependencies = [123]\n# ///\n",
        "# /// script\n# [tool.webcompy]\n# unknown_key = true\n# ///\n",
        "# /// script\n# [tool.webcompy]\n# port = true\n# ///\n",
        "# /// script\n# [tool.webcompy]\n# port = 0\n# ///\n",
        "# /// script\n# [tool.webcompy]\n# port = 65536\n# ///\n",
        '# /// script\n# [tool.webcompy]\n# port = "8080"\n# ///\n',
        '# /// script\n# [tool.webcompy]\n# dist = ""\n# ///\n',
        '# /// script\n# [tool.webcompy]\n# out = "   "\n# ///\n',
        '# /// script\n# [tool.webcompy]\n# single_file = "yes"\n# ///\n',
        '# /// script\n# [tool.webcompy]\n# wasm_serving = "invalid"\n# ///\n',
        '# /// script\n# [tool.webcompy]\n# runtime_serving = "invalid"\n# ///\n',
        '# /// script\n# [tool.webcompy]\n# wheel_mode = "invalid"\n# ///\n',
        '# /// script\n# [tool.webcompy]\n# out = "a.html"\n# dist = "public"\n# ///\n',
    ],
)
def test_parse_pep723_metadata_fails_closed(tmp_path: Path, source: str) -> None:
    with pytest.raises(WebComPyCliException):
        parse_pep723_metadata(source, tmp_path / "bad.py")


def test_resolve_script_dependencies_merges_dedups_and_strips_host_packages() -> None:
    resolved = resolve_script_dependencies(
        ["webcompy", "NumPy>=1.26", "webcompy_cli", "httpx", "WEBCOMPY.SERVER"],
        ["numpy", "webcompy-testing", "pandas>=2.0", "HTTPX>=0.27", " "],
    )
    assert resolved == ["NumPy>=1.26", "httpx", "pandas>=2.0"]
    assert resolve_script_dependencies(["webcompy", "webcompy-cli"]) == []


def test_resolve_script_cache_dir_by_platform(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    assert resolve_script_cache_dir() == tmp_path / "xdg" / "webcompy" / "script-cache"

    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    assert resolve_script_cache_dir() == tmp_path / "home" / ".cache" / "webcompy" / "script-cache"

    monkeypatch.setattr(sys, "platform", "darwin")
    assert resolve_script_cache_dir() == tmp_path / "home" / "Library" / "Caches" / "webcompy" / "script-cache"

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "localapp"))
    assert resolve_script_cache_dir() == tmp_path / "localapp" / "webcompy" / "script-cache"


def test_staging_wraps_single_elements_component_and_isolates_env(tmp_path: Path) -> None:
    _write(tmp_path / ".env", "SECRET=do-not-read\n")
    script = _write(
        tmp_path / "elem_app.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import h1\n"
        "@define_component('sr-elem-hello')\n"
        "def SrElemHello(context: ComponentContext):\n"
        "    return h1['Hello Elements']\n",
    )
    staging = create_script_staging(script)
    try:
        _clear_staged_modules()
        assert not (staging.package_dir / ".env").exists()
        assert staging.lockfile_path.parent == staging.staging_root
        assert staging.modules_dir == resolve_script_cache_dir()
        cfg, output = load_staged_build_config(
            staging,
            pep723=Pep723Metadata(),
            cli_args={"single_file": True},
        )
        assert cfg.dependencies == []
        assert cfg._modules_dir == staging.modules_dir
        assert cfg._lockfile_path == staging.lockfile_path
        assert output.mode == "file"
        assert output.path == (Path.cwd() / "elem_app.html").absolute()
        rendered = _render(cfg.app)
        assert "Hello Elements" in rendered
    finally:
        cleanup_script_staging(staging)
    assert not staging.staging_root.exists()


def test_staging_wraps_single_flow_component_preserving_module(tmp_path: Path) -> None:
    script = _write(
        tmp_path / "flow_app.py",
        "from webcompy.flow import FlowUI, define_flow_component\n"
        "@define_flow_component('sr-flow-hello')\n"
        "def SrFlowHello(ui: FlowUI):\n"
        "    ui.heading('Hello Flow Script')\n",
    )
    staging = create_script_staging(script)
    try:
        _clear_staged_modules()
        cfg, _ = load_staged_build_config(staging, pep723=Pep723Metadata(), cli_args={})
        rendered = _render(cfg.app)
        assert "Hello Flow Script" in rendered
    finally:
        cleanup_script_staging(staging)


def test_staging_wraps_reactive_view_component_and_ignores_imports(tmp_path: Path) -> None:
    helper = _write(
        tmp_path / "helper_comp.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import span\n"
        "@define_component('sr-imported-helper')\n"
        "def SrImportedHelper(context: ComponentContext):\n"
        "    return span['Imported']\n",
    )
    script = _write(
        tmp_path / "rv_app.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "from webcompy.reactive_view import reactive_view\n"
        "from webcompy.signal import Signal\n"
        "from helper_comp import SrImportedHelper\n"
        "@define_component('sr-rv-hello')\n"
        "def SrRvHello(context: ComponentContext):\n"
        "    flag = Signal(True)\n"
        "    with reactive_view:\n"
        "        if flag.value:\n"
        "            return p['RV Active']\n"
        "        else:\n"
        "            return p['RV Inactive']\n",
    )
    sys.path.insert(0, str(helper.parent))
    staging = create_script_staging(script)
    try:
        _clear_staged_modules()
        cfg, _ = load_staged_build_config(staging, pep723=Pep723Metadata(), cli_args={})
        rendered = _render(cfg.app)
        assert "RV Active" in rendered
    finally:
        cleanup_script_staging(staging)
        sys.path.remove(str(helper.parent))
        sys.modules.pop("helper_comp", None)


def test_staging_app_priority_and_explicit_attr_and_errors(tmp_path: Path) -> None:
    script = _write(
        tmp_path / "multi.py",
        "from webcompy.app import WebComPyApp\n"
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('sr-multi-one')\n"
        "def First(context: ComponentContext):\n"
        "    return p['First']\n"
        "@define_component('sr-multi-two')\n"
        "def Second(context: ComponentContext):\n"
        "    return p['Second']\n"
        "NOT_APP = 42\n"
        "app = WebComPyApp(root_component=First)\n",
    )
    s1 = create_script_staging(script)
    try:
        _clear_staged_modules()
        cfg, _ = load_staged_build_config(s1, pep723=Pep723Metadata(), cli_args={})
        assert "First" in _render(cfg.app)
    finally:
        cleanup_script_staging(s1)

    s2 = create_script_staging(script, target_attr="Second")
    try:
        _clear_staged_modules()
        cfg, _ = load_staged_build_config(s2, pep723=Pep723Metadata(), cli_args={})
        assert "Second" in _render(cfg.app)
    finally:
        cleanup_script_staging(s2)

    s3 = create_script_staging(script, target_attr="NOT_APP")
    try:
        _clear_staged_modules()
        with pytest.raises(WebComPyCliException, match="NOT_APP"):
            load_staged_build_config(s3, pep723=Pep723Metadata(), cli_args={})
    finally:
        cleanup_script_staging(s3)

    ambiguous = _write(
        tmp_path / "ambig.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('sr-ambig-a')\n"
        "def Alpha(context: ComponentContext):\n"
        "    return p['A']\n"
        "@define_component('sr-ambig-b')\n"
        "def Beta(context: ComponentContext):\n"
        "    return p['B']\n",
    )
    s4 = create_script_staging(ambiguous)
    try:
        _clear_staged_modules()
        with pytest.raises(WebComPyCliException, match="Alpha"):
            load_staged_build_config(s4, pep723=Pep723Metadata(), cli_args={})
    finally:
        cleanup_script_staging(s4)

    empty = _write(tmp_path / "empty.py", "x = 123\n")
    s5 = create_script_staging(empty)
    try:
        _clear_staged_modules()
        with pytest.raises(WebComPyCliException, match="No WebComPyApp"):
            load_staged_build_config(s5, pep723=Pep723Metadata(), cli_args={})
    finally:
        cleanup_script_staging(s5)


def test_cross_source_output_override_and_locked_port(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    script = _write(
        tmp_path / "cfg_app.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('sr-cfg-hello')\n"
        "def SrCfgHello(context: ComponentContext):\n"
        "    return p['Config']\n",
    )
    t1 = resolve_script_output_target(
        script,
        pep723_config=Pep723Config(dist="public", single_file=True),
        cli_args={"out": "report.html"},
        single_file=True,
    )
    assert t1.mode == "file"
    assert t1.path == (tmp_path / "report.html").absolute()

    t2 = resolve_script_output_target(
        script,
        pep723_config=Pep723Config(out="report.html", single_file=True),
        cli_args={"dist": "build"},
        single_file=True,
    )
    assert t2.mode == "dir"
    assert t2.path == (tmp_path / "build").absolute()

    with pytest.raises(WebComPyCliException):
        resolve_script_output_target(
            script,
            pep723_config=Pep723Config(out="report.html"),
            cli_args={},
            single_file=False,
        )

    staging = create_script_staging(script)
    try:
        _clear_staged_modules()
        cfg, _ = load_staged_build_config(
            staging,
            pep723=Pep723Metadata(config=Pep723Config(port=9999, wheel_mode="split")),
            cli_args={},
            locked_port=8123,
        )
        assert cfg.server.port == 8123
        assert cfg.wheel_mode == "split"
    finally:
        cleanup_script_staging(staging)


def test_refresh_script_staging_updates_same_size_edit(tmp_path: Path) -> None:
    script = _write(
        tmp_path / "reload_app.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('sr-reload-hello')\n"
        "def SrReloadHello(context: ComponentContext):\n"
        "    return p['AAAA']\n",
    )
    staging = create_script_staging(script)
    try:
        _clear_staged_modules()
        cfg1, _ = load_staged_build_config(staging, pep723=Pep723Metadata(), cli_args={})
        assert "AAAA" in _render(cfg1.app)

        _write(
            script,
            "from webcompy.components import ComponentContext, define_component\n"
            "from webcompy.elements import p\n"
            "@define_component('sr-reload-hello')\n"
            "def SrReloadHello(context: ComponentContext):\n"
            "    return p['BBBB']\n",
        )
        refresh_script_staging(staging)
        _clear_staged_modules()
        cfg2, _ = load_staged_build_config(staging, pep723=Pep723Metadata(), cli_args={})
        assert "BBBB" in _render(cfg2.app)
    finally:
        cleanup_script_staging(staging)


def test_validate_safe_dist_dir_refuses_cwd_ancestor_and_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sub = tmp_path / "a" / "b"
    sub.mkdir(parents=True)
    monkeypatch.chdir(sub)

    with pytest.raises(WebComPyCliException):
        validate_safe_dist_dir(sub)
    with pytest.raises(WebComPyCliException):
        validate_safe_dist_dir(tmp_path / "a")
    with pytest.raises(WebComPyCliException):
        validate_safe_dist_dir(Path(sub.anchor))

    validate_safe_dist_dir(sub / "dist")


def test_load_staged_build_config_for_server_ignores_single_file_and_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    script = _write(
        tmp_path / "single_file_script.py",
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('sr-server-sf')\n"
        "def SrServerSf(context: ComponentContext):\n"
        "    return p['Server Mode']\n",
    )
    staging = create_script_staging(script)
    try:
        _clear_staged_modules()
        cfg, output = load_staged_build_config(
            staging,
            pep723=Pep723Metadata(config=Pep723Config(single_file=True, out="report.html")),
            cli_args={"standalone": True},
            for_server=True,
        )
        assert cfg.single_file is False
        assert cfg.standalone is True
        assert output.mode == "dir"
        captured = capsys.readouterr()
        assert "single_file=True applies only to 'webcompy generate'" in captured.err
    finally:
        cleanup_script_staging(staging)


def test_load_staged_build_config_normalizes_pep723_deps_for_lockfile_and_classifier(tmp_path: Path) -> None:
    from webcompy_cli._dependency_resolver import PackageKind, classify_dependencies
    from webcompy_cli._lockfile import Lockfile, WasmPackageEntry, validate_lockfile

    script = _write(
        tmp_path / "deps_app.py",
        "# /// script\n"
        '# dependencies = ["webcompy", "NumPy>=1.26", "Pandas>=2.0"]\n'
        "# ///\n"
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import p\n"
        "@define_component('sr-deps-norm')\n"
        "def SrDepsNorm(context: ComponentContext):\n"
        "    return p['Deps OK']\n",
    )
    meta = parse_pep723_metadata(script.read_text(encoding="utf-8"), script)
    staging = create_script_staging(script)
    try:
        _clear_staged_modules()
        cfg, _ = load_staged_build_config(staging, pep723=meta, cli_args={})
        assert cfg.dependencies == ["numpy", "pandas"]

        fake_lock = {
            "packages": {
                "numpy": {
                    "version": "2.0.0",
                    "file_name": "numpy-2.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl",
                    "sha256": "aaa",
                    "package_type": "package",
                    "imports": ["numpy"],
                    "depends": [],
                },
                "pandas": {
                    "version": "2.2.0",
                    "file_name": "pandas-2.2.0-cp312-cp312-pyodide_2024_0_wasm32.whl",
                    "sha256": "bbb",
                    "package_type": "package",
                    "imports": ["pandas"],
                    "depends": [],
                },
            }
        }
        classified, errors, _ = classify_dependencies(cfg.dependencies, fake_lock)
        assert errors == []
        assert [(c.name, c.kind) for c in classified] == [
            ("numpy", PackageKind.WASM),
            ("pandas", PackageKind.WASM),
        ]

        lockfile = Lockfile(
            pyodide_version="0.27.0",
            wasm_packages={
                "numpy": WasmPackageEntry(version="2.0.0", file_name="numpy-2.0.0.whl", sha256="aaa"),
                "pandas": WasmPackageEntry(version="2.2.0", file_name="pandas-2.2.0.whl", sha256="bbb"),
            },
            pure_python_packages={},
        )
        assert validate_lockfile(lockfile, cfg.dependencies) == []
    finally:
        cleanup_script_staging(staging)
