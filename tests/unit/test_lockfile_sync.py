import types
from typing import Any, cast
from unittest.mock import patch

import pytest

from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._lockfile import Lockfile, PurePythonPackageEntry, WasmPackageEntry
from webcompy_cli._lockfile_sync import (
    discover_project_root,
    discover_requirements_path,
    export_requirements,
    install_requirements,
    record_requirements_path,
    resolve_dependencies,
    sync,
    sync_from_pyproject_toml,
    sync_from_requirements_txt,
)
from webcompy_cli.config._build_config import WebComPyBuildConfig
from webcompy_cli.config._server_config import LockfileSyncConfig


class TestDiscoverProjectRoot:
    def test_pyproject_in_parent(self, tmp_path):
        parent = tmp_path / "project"
        parent.mkdir()
        (parent / "pyproject.toml").write_text("[project]\nname='test'\n")
        app_dir = parent / "my_app"
        app_dir.mkdir()
        result = discover_project_root(app_dir)
        assert result == parent

    def test_pyproject_in_grandparent(self, tmp_path):
        grandparent = tmp_path / "workspace" / "project"
        grandparent.mkdir(parents=True)
        (grandparent / "pyproject.toml").write_text("[project]\nname='test'\n")
        app_dir = grandparent / "pkg" / "my_app"
        app_dir.mkdir(parents=True)
        result = discover_project_root(app_dir)
        assert result == grandparent

    def test_pyproject_in_app_dir_itself(self, tmp_path):
        app_dir = tmp_path / "my_app"
        app_dir.mkdir()
        (app_dir / "pyproject.toml").write_text("[project]\nname='test'\n")
        result = discover_project_root(app_dir)
        assert result == app_dir

    def test_no_pyproject_raises(self, tmp_path):
        app_dir = tmp_path / "app"
        app_dir.mkdir()
        with pytest.raises(WebComPyCliException, match=r"pyproject\.toml"):
            discover_project_root(app_dir)

    def test_nearest_pyproject_wins(self, tmp_path):
        root = tmp_path / "root"
        root.mkdir()
        (root / "pyproject.toml").write_text("[project]\nname='root'\n")
        sub = root / "sub"
        sub.mkdir()
        (sub / "pyproject.toml").write_text("[project]\nname='sub'\n")
        result = discover_project_root(sub)
        assert result == sub


class TestDiscoverRequirementsPath:
    def test_explicit_relative_path(self, tmp_path):
        app_dir = tmp_path / "project" / "my_app"
        app_dir.mkdir(parents=True)
        (tmp_path / "project" / "pyproject.toml").write_text("[project]\n")
        config = LockfileSyncConfig(requirements_path="../requirements.txt")
        result = discover_requirements_path(app_dir, config)
        assert result == (app_dir / "../requirements.txt").resolve()

    def test_explicit_absolute_path(self, tmp_path):
        app_dir = tmp_path / "project" / "my_app"
        app_dir.mkdir(parents=True)
        abs_path = tmp_path / "custom_requirements.txt"
        config = LockfileSyncConfig(requirements_path=str(abs_path))
        result = discover_requirements_path(app_dir, config)
        assert result == abs_path

    def test_auto_discovery(self, tmp_path):
        root = tmp_path / "project"
        root.mkdir()
        (root / "pyproject.toml").write_text("[project]\n")
        app_dir = root / "my_app"
        app_dir.mkdir()
        result = discover_requirements_path(app_dir, LockfileSyncConfig())
        assert result == root / "requirements.txt"

    def test_auto_discovery_default_config(self, tmp_path):
        root = tmp_path / "project"
        root.mkdir()
        (root / "pyproject.toml").write_text("[project]\n")
        app_dir = root / "my_app"
        app_dir.mkdir()
        result = discover_requirements_path(app_dir, None)
        assert result == root / "requirements.txt"


class TestLockfileSyncConfig:
    def test_defaults(self):
        config = LockfileSyncConfig()
        assert config.requirements_path is None
        assert config.sync_group is None

    def test_with_sync_group(self):
        config = LockfileSyncConfig(sync_group="browser")
        assert config.sync_group == "browser"
        assert config.requirements_path is None

    def test_with_requirements_path(self):
        config = LockfileSyncConfig(requirements_path="../requirements.txt")
        assert config.requirements_path == "../requirements.txt"
        assert config.sync_group is None


class _FakeModule:
    def __init__(self, path=None):
        self.__file__ = str(path or "/fake/module.py")
        self.app = None


def _make_lockfile():
    return Lockfile(
        pyodide_version="0.24.0",
        wasm_packages={
            "numpy": WasmPackageEntry(
                version="2.2.5", file_name="numpy-2.2.5-cp312-cp312/emscripten_3_1_58_wasm32.whl"
            ),
        },
        pure_python_packages={
            "jinja2": PurePythonPackageEntry(
                version="3.1.6",
                source="explicit",
                in_pyodide_cdn=True,
                pyodide_file_name="Jinja2-3.1.6-cp312-cp312-emscripten_3_1_58_wasm32.whl",
                pyodide_sha256="abc",
            ),
            "markupsafe": PurePythonPackageEntry(version="2.1.5", source="explicit", in_pyodide_cdn=False),
            "click": PurePythonPackageEntry(version="8.1.7", source="explicit", in_pyodide_cdn=False),
        },
    )


class TestExportRequirements:
    def test_all_packages(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "requirements.txt"
        export_requirements(lockfile, path)
        content = path.read_text(encoding="utf-8")
        assert "markupsafe==2.1.5" in content
        assert "click==8.1.7" in content
        assert "jinja2==3.1.6" in content
        assert "numpy==2.2.5" in content

    def test_sorted_alphabetically(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "requirements.txt"
        export_requirements(lockfile, path)
        lines = path.read_text(encoding="utf-8").strip().split("\n")
        entries = [line for line in lines if not line.startswith("#") and line]
        assert entries == sorted(entries, key=str.lower)

    def test_header_comment(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "requirements.txt"
        export_requirements(lockfile, path)
        lines = path.read_text(encoding="utf-8").split("\n")
        assert lines[0] == "# Generated by webcompy lock --export"
        assert lines[1] == ""

    def test_empty_lockfile(self, tmp_path):
        lockfile = Lockfile(pyodide_version="0.24.0")
        path = tmp_path / "requirements.txt"
        export_requirements(lockfile, path)
        content = path.read_text(encoding="utf-8")
        lines = content.strip().split("\n")
        assert lines[0] == "# Generated by webcompy lock --export"

    def test_creates_parent_dirs(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "sub" / "dir" / "requirements.txt"
        export_requirements(lockfile, path)
        assert path.exists()


class TestRecordRequirementsPath:
    def test_adds_config_to_file(self, tmp_path):
        app_dir = tmp_path / "project" / "my_app"
        app_dir.mkdir(parents=True)
        (tmp_path / "project" / "pyproject.toml").write_text("[project]\n")
        config_path = app_dir / "webcompy_config.py"
        config_path.write_text(
            "from webcompy_cli.config._build_config import WebComPyBuildConfig\n\n"
            "config = WebComPyBuildConfig(app_module=None)\n",
            encoding="utf-8",
        )
        record_requirements_path(app_dir, tmp_path / "project" / "requirements.txt", config_path)
        content = config_path.read_text(encoding="utf-8")
        assert "LockfileSyncConfig" in content

    def test_existing_config_no_change(self, tmp_path, capsys):
        app_dir = tmp_path / "project" / "my_app"
        app_dir.mkdir(parents=True)
        (tmp_path / "project" / "pyproject.toml").write_text("[project]\n")
        config_path = app_dir / "webcompy_config.py"
        original = (
            "from webcompy_cli.config._build_config import WebComPyBuildConfig\n"
            "from webcompy_cli.config._server_config import LockfileSyncConfig\n\n"
            "config = WebComPyBuildConfig(app_module=None,\n"
            "    lockfile_sync_config=LockfileSyncConfig(sync_group='browser'))\n"
        )
        config_path.write_text(original, encoding="utf-8")
        record_requirements_path(app_dir, tmp_path / "project" / "requirements.txt", config_path)
        content = config_path.read_text(encoding="utf-8")
        assert content == original

    def test_record_requirements_path_round_trips_through_discover_config(self, tmp_path, monkeypatch):
        from webcompy_cli._utils import discover_config

        app_dir = tmp_path / "project" / "rt_app"
        app_dir.mkdir(parents=True)
        (app_dir / "__init__.py").write_text("", encoding="utf-8")
        (app_dir / "app_mod.py").write_text("app = None\n", encoding="utf-8")
        (tmp_path / "project" / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
        config_path = app_dir / "webcompy_config.py"
        config_path.write_text(
            "from rt_app import app_mod\n"
            "from webcompy_cli.config._build_config import WebComPyBuildConfig\n\n"
            "config = WebComPyBuildConfig(app_module=app_mod)\n",
            encoding="utf-8",
        )
        record_requirements_path(app_dir, tmp_path / "project" / "requirements.txt", config_path)
        monkeypatch.syspath_prepend(str(tmp_path / "project"))
        discovered = discover_config("rt_app.webcompy_config")
        assert discovered.lockfile_sync_config is not None
        assert discovered.lockfile_sync_config.requirements_path == "../requirements.txt"


class TestSyncFromRequirementsTxt:
    def test_matching_versions(self, tmp_path):
        lockfile = _make_lockfile()
        req_path = tmp_path / "requirements.txt"
        req_path.write_text(
            "markupsafe==2.1.5\nclick==8.1.7\njinja2==3.1.6\n",
            encoding="utf-8",
        )
        lines = sync_from_requirements_txt(lockfile, req_path)
        assert "✓ markupsafe: 2.1.5 (matches)" in lines
        assert "✓ click: 8.1.7 (matches)" in lines
        assert "✓ jinja2: 3.1.6 (matches)" in lines

    def test_version_mismatch(self, tmp_path):
        lockfile = _make_lockfile()
        req_path = tmp_path / "requirements.txt"
        req_path.write_text("markupsafe==3.0.2\n", encoding="utf-8")
        lines = sync_from_requirements_txt(lockfile, req_path)
        mismatch_lines = [line for line in lines if "mismatch" in line]
        assert len(mismatch_lines) == 1
        assert "markupsafe" in mismatch_lines[0]

    def test_extra_entry(self, tmp_path):
        lockfile = _make_lockfile()
        req_path = tmp_path / "requirements.txt"
        req_path.write_text("some-tool==1.0.0\n", encoding="utf-8")
        lines = sync_from_requirements_txt(lockfile, req_path)
        assert any("some_tool" in line and "not in lock file" in line for line in lines)

    def test_wasm_package_in_requirements(self, tmp_path):
        lockfile = _make_lockfile()
        req_path = tmp_path / "requirements.txt"
        req_path.write_text("numpy==2.2.5\n", encoding="utf-8")
        lines = sync_from_requirements_txt(lockfile, req_path)
        assert "✓ numpy: 2.2.5 (matches)" in lines

    def test_no_requirements_txt(self, tmp_path):
        lockfile = _make_lockfile()
        req_path = tmp_path / "requirements.txt"
        lines = sync_from_requirements_txt(lockfile, req_path)
        assert any("No requirements.txt" in line for line in lines)


class TestSyncFromPyprojectToml:
    def test_pinned_matching(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "pyproject.toml"
        path.write_text(
            '[project]\nname = "test"\ndependencies = ["markupsafe==2.1.5", "click==8.1.7"]\n',
            encoding="utf-8",
        )
        lines = sync_from_pyproject_toml(lockfile, path)
        assert "✓ markupsafe: 2.1.5 (matches)" in lines

    def test_unpinned_entry(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "pyproject.toml"
        path.write_text(
            '[project]\nname = "test"\ndependencies = ["markupsafe>=2.0"]\n',
            encoding="utf-8",
        )
        lines = sync_from_pyproject_toml(lockfile, path)
        assert any("not pinned" in line for line in lines)

    def test_bare_name(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "pyproject.toml"
        path.write_text(
            '[project]\nname = "test"\ndependencies = ["click"]\n',
            encoding="utf-8",
        )
        lines = sync_from_pyproject_toml(lockfile, path)
        lines_str = "\n".join(lines)
        assert "no version specifier" in lines_str

    def test_sync_group(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "pyproject.toml"
        path.write_text(
            '[project]\nname = "test"\ndependencies = []\n\n[project.optional-dependencies]\nbrowser = ["markupsafe==2.1.5"]\n',
            encoding="utf-8",
        )
        lines = sync_from_pyproject_toml(lockfile, path, sync_group="browser")
        assert "✓ markupsafe: 2.1.5 (matches)" in lines

    def test_sync_group_missing(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "pyproject.toml"
        path.write_text(
            '[project]\nname = "test"\ndependencies = []\n\n[project.optional-dependencies]\nbrowser = []\n',
            encoding="utf-8",
        )
        lines = sync_from_pyproject_toml(lockfile, path, sync_group="dev")
        assert any("dev" in line for line in lines)

    def test_no_project_dependencies(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "pyproject.toml"
        path.write_text('[project]\nname = "test"\n', encoding="utf-8")
        lines = sync_from_pyproject_toml(lockfile, path)
        assert any("No [project.dependencies]" in line for line in lines)

    def test_no_optional_dependencies(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "pyproject.toml"
        path.write_text('[project]\nname = "test"\n', encoding="utf-8")
        lines = sync_from_pyproject_toml(lockfile, path, sync_group="browser")
        assert any("optional-dependencies" in line for line in lines)


class TestSync:
    def test_both_files_exist(self, tmp_path):
        lockfile = _make_lockfile()
        (tmp_path / "requirements.txt").write_text("markupsafe==2.1.5\n", encoding="utf-8")
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "test"\ndependencies = ["click==8.1.7"]\n', encoding="utf-8"
        )
        lines = sync(lockfile, tmp_path)
        assert any("requirements.txt" in line for line in lines)
        assert any("pyproject.toml" in line for line in lines)

    def test_only_pyproject_toml(self, tmp_path):
        lockfile = _make_lockfile()
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "test"\ndependencies = ["markupsafe==2.1.5"]\n', encoding="utf-8"
        )
        lines = sync(lockfile, tmp_path)
        assert any("pyproject.toml" in line for line in lines)

    def test_neither_file(self, tmp_path):
        lockfile = _make_lockfile()
        (tmp_path / "pyproject.toml").write_text('[project]\nname="test"\n', encoding="utf-8")
        lines = sync(lockfile, tmp_path / "nonexistent")
        assert any("No requirements.txt" in line for line in lines)


class TestInstallRequirements:
    def test_uses_uv_when_available(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "requirements.txt"
        with (
            patch("webcompy_cli._lockfile_sync.shutil.which", return_value="/usr/bin/uv"),
            patch("webcompy_cli._lockfile_sync.subprocess.run") as mock_run,
        ):
            mock_run.return_value = types.SimpleNamespace(returncode=0)
            install_requirements(lockfile, path)
        mock_run.assert_called_once()
        call_args = mock_run.call_args[0][0]
        assert call_args[0] == "uv"
        assert "pip" in call_args
        assert "-r" in call_args

    def test_uses_pip_when_uv_not_available(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "requirements.txt"
        with (
            patch("webcompy_cli._lockfile_sync.shutil.which", return_value=None),
            patch("webcompy_cli._lockfile_sync.subprocess.run") as mock_run,
        ):
            mock_run.return_value = types.SimpleNamespace(returncode=0)
            install_requirements(lockfile, path)
        mock_run.assert_called_once()
        call_args = mock_run.call_args[0][0]
        assert "-m" in call_args
        assert "pip" in call_args

    def test_propagates_nonzero_exit_code(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "requirements.txt"
        with (
            patch("webcompy_cli._lockfile_sync.shutil.which", return_value="/usr/bin/uv"),
            patch("webcompy_cli._lockfile_sync.subprocess.run") as mock_run,
            pytest.raises(SystemExit) as exc_info,
        ):
            mock_run.return_value = types.SimpleNamespace(returncode=1)
            install_requirements(lockfile, path)
        assert exc_info.value.code == 1

    def test_exports_before_installing(self, tmp_path):
        lockfile = _make_lockfile()
        path = tmp_path / "requirements.txt"
        call_order = []

        def mock_export(lockfile_arg, path_arg):
            call_order.append("export")

        def mock_run_fn(*args, **kwargs):
            call_order.append("install")
            return types.SimpleNamespace(returncode=0)

        with (
            patch("webcompy_cli._lockfile_sync.export_requirements", side_effect=mock_export),
            patch("webcompy_cli._lockfile_sync.subprocess.run", side_effect=mock_run_fn),
            patch("webcompy_cli._lockfile_sync.shutil.which", return_value="/usr/bin/uv"),
        ):
            install_requirements(lockfile, path)
        assert call_order == ["export", "install"]


class TestResolveDependencies:
    def test_explicit_dependencies_not_overwritten(self, tmp_path):
        app_dir = tmp_path / "my_app"
        app_dir.mkdir()
        build_config = WebComPyBuildConfig(
            app_module=cast("Any", _FakeModule(app_dir)),
            dependencies=["numpy"],
        )
        resolve_dependencies(build_config)
        assert build_config.dependencies == ["numpy"]

    def test_auto_populate_from_project_dependencies(self, tmp_path):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\ndependencies = ["flask>=3.0", "click==8.1.7"]\n',
            encoding="utf-8",
        )
        app_dir = tmp_path / "my_app"
        app_dir.mkdir()
        build_config = WebComPyBuildConfig(
            app_module=cast("Any", _FakeModule(app_dir)),
            dependencies=None,
        )
        with patch("webcompy_cli._lockfile_sync.discover_project_root", return_value=tmp_path):
            resolve_dependencies(build_config)
        assert build_config.dependencies == ["flask", "click"]

    def test_auto_populate_from_optional_dependencies(self, tmp_path):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\ndependencies = []\n\n[project.optional-dependencies]\nbrowser = ["numpy", "matplotlib"]\n',
            encoding="utf-8",
        )
        app_dir = tmp_path / "my_app"
        app_dir.mkdir()
        build_config = WebComPyBuildConfig(
            app_module=cast("Any", _FakeModule(app_dir)),
            dependencies=None,
            dependencies_from="browser",
        )
        with patch("webcompy_cli._lockfile_sync.discover_project_root", return_value=tmp_path):
            resolve_dependencies(build_config)
        assert build_config.dependencies == ["numpy", "matplotlib"]

    def test_no_pyproject_raises(self, tmp_path):
        app_dir = tmp_path / "no_project" / "my_app"
        app_dir.mkdir(parents=True)
        build_config = WebComPyBuildConfig(
            app_module=cast("Any", _FakeModule(app_dir)),
            dependencies=None,
        )
        with pytest.raises(WebComPyCliException, match=r"pyproject\.toml"):
            resolve_dependencies(build_config)

    def test_missing_optional_group_raises(self, tmp_path):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\ndependencies = []\n\n[project.optional-dependencies]\nbrowser = []\n',
            encoding="utf-8",
        )
        app_dir = tmp_path / "my_app"
        app_dir.mkdir()
        build_config = WebComPyBuildConfig(
            app_module=cast("Any", _FakeModule(app_dir)),
            dependencies=None,
            dependencies_from="dev",
        )
        with (
            patch("webcompy_cli._lockfile_sync.discover_project_root", return_value=tmp_path),
            pytest.raises(WebComPyCliException, match="dev"),
        ):
            resolve_dependencies(build_config)

    def test_version_specifiers_stripped(self, tmp_path):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\ndependencies = ["flask>=3.0", "numpy==2.2.5"]\n',
            encoding="utf-8",
        )
        app_dir = tmp_path / "my_app"
        app_dir.mkdir()
        build_config = WebComPyBuildConfig(
            app_module=cast("Any", _FakeModule(app_dir)),
            dependencies=None,
        )
        with patch("webcompy_cli._lockfile_sync.discover_project_root", return_value=tmp_path):
            resolve_dependencies(build_config)
        assert build_config.dependencies == ["flask", "numpy"]

    def test_dependencies_from_sync_group_mismatch_warning(self, tmp_path, capsys):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\n\n[project.optional-dependencies]\nbrowser = ["flask"]\n',
            encoding="utf-8",
        )
        app_dir = tmp_path / "my_app"
        app_dir.mkdir()
        build_config = WebComPyBuildConfig(
            app_module=cast("Any", _FakeModule(app_dir)),
            dependencies=None,
            dependencies_from="browser",
            lockfile_sync_config=LockfileSyncConfig(sync_group="deps"),
        )
        with patch("webcompy_cli._lockfile_sync.discover_project_root", return_value=tmp_path):
            resolve_dependencies(build_config)
        captured = capsys.readouterr()
        assert "differs from" in captured.err


class TestLockArgParser:
    def test_export_flag(self):
        import sys

        from webcompy_cli._argparser import get_params

        original_argv = sys.argv
        sys.argv = ["webcompy", "lock", "--export"]
        try:
            command, args = get_params()
            assert command == "lock"
            assert args.get("export") is True
            assert args.get("sync") is not True
            assert args.get("install") is not True
        finally:
            sys.argv = original_argv

    def test_sync_flag(self):
        import sys

        from webcompy_cli._argparser import get_params

        original_argv = sys.argv
        sys.argv = ["webcompy", "lock", "--sync"]
        try:
            command, args = get_params()
            assert command == "lock"
            assert args.get("sync") is True
            assert args.get("export") is not True
            assert args.get("install") is not True
        finally:
            sys.argv = original_argv

    def test_install_flag(self):
        import sys

        from webcompy_cli._argparser import get_params

        original_argv = sys.argv
        sys.argv = ["webcompy", "lock", "--install"]
        try:
            command, args = get_params()
            assert command == "lock"
            assert args.get("install") is True
            assert args.get("export") is not True
            assert args.get("sync") is not True
        finally:
            sys.argv = original_argv

    def test_no_flags(self):
        import sys

        from webcompy_cli._argparser import get_params

        original_argv = sys.argv
        sys.argv = ["webcompy", "lock"]
        try:
            command, args = get_params()
            assert command == "lock"
            assert args.get("export") is not True
            assert args.get("sync") is not True
            assert args.get("install") is not True
        finally:
            sys.argv = original_argv

    def test_mutually_exclusive_flags(self):
        import sys

        from webcompy_cli._argparser import get_params

        for combo in [["--export", "--sync"], ["--export", "--install"], ["--sync", "--install"]]:
            original_argv = sys.argv
            sys.argv = ["webcompy", "lock", *combo]
            try:
                with pytest.raises(SystemExit):
                    get_params()
            finally:
                sys.argv = original_argv


class TestWorkerLockfileSyncAndCommands:
    def _make_worker_lockfile(self):
        from webcompy_cli._lockfile import WorkerLockEntry

        return Lockfile(
            pyodide_version="314.0.3",
            pure_python_packages={
                "click": PurePythonPackageEntry(version="8.1.7", source="explicit", in_pyodide_cdn=False),
            },
            workers={
                "chart": WorkerLockEntry(
                    wasm_packages={
                        "numpy": WasmPackageEntry(version="2.4.3", file_name="numpy.whl", source="explicit"),
                    },
                    pure_python_packages={
                        "cycler": PurePythonPackageEntry(version="0.12.1", source="explicit", in_pyodide_cdn=True),
                    },
                )
            },
        )

    def test_export_and_install_include_worker_union_deduplicated(self, tmp_path):
        from webcompy_cli._lockfile import WorkerLockEntry

        lockfile = self._make_worker_lockfile()
        lockfile.workers["other"] = WorkerLockEntry(
            wasm_packages={"numpy": WasmPackageEntry(version="2.4.3", file_name="numpy.whl", source="explicit")},
        )
        req_path = tmp_path / "requirements.txt"
        export_requirements(lockfile, req_path)
        lines = [
            line for line in req_path.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")
        ]
        assert lines == ["click==8.1.7", "cycler==0.12.1", "numpy==2.4.3"]

    def test_sync_checks_requirements_txt_and_worker_optional_group(self, tmp_path):
        from webcompy_cli.config._build_config import WorkerBuildConfig

        lockfile = self._make_worker_lockfile()
        (tmp_path / "requirements.txt").write_text(
            "click==8.1.7\nnumpy==2.4.3\ncycler==0.12.1\n",
            encoding="utf-8",
        )
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "demo"\ndependencies = ["click==8.1.7"]\n\n'
            '[project.optional-dependencies]\nworker-chart = ["numpy==2.4.3", "cycler==0.12.1"]\n',
            encoding="utf-8",
        )
        report = sync(
            lockfile,
            tmp_path,
            worker_configs={"chart": WorkerBuildConfig(dependencies_from="worker-chart")},
        )
        joined = "\n".join(report)
        assert "✓ click: 8.1.7 (matches)" in joined
        assert "✓ numpy: 2.4.3 (matches)" in joined
        assert "✓ cycler: 0.12.1 (matches)" in joined
        assert "worker 'chart'" in joined

        explicit_report = sync(
            lockfile,
            tmp_path,
            worker_configs={"chart": WorkerBuildConfig(dependencies=["numpy", "missing_dep"])},
        )
        explicit_joined = "\n".join(explicit_report)
        assert "✓ numpy: 2.4.3 (matches)" in explicit_joined
        assert "⚠ missing_dep: not in worker 'chart' lock entry" in explicit_joined

    def test_lock_command_passes_worker_dependencies(self, tmp_path, monkeypatch):
        from webcompy.app import WebComPyApp
        from webcompy.components import define_component
        from webcompy.elements import raw as html
        from webcompy.worker import WebWorker
        from webcompy_cli._lock import lock_command
        from webcompy_cli.config._build_config import WorkerBuildConfig

        @define_component()
        def LockRoot(_ctx):
            return html.DIV({}, "ok")

        pkg_dir = tmp_path / "lock_app"
        pkg_dir.mkdir()
        (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
        app = WebComPyApp(root_component=LockRoot)
        app.workers.register(WebWorker("chart", script="chart.py"))
        fake_mod = types.SimpleNamespace(__file__=str(pkg_dir / "app.py"), app=app)
        cfg = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={"chart": WorkerBuildConfig(dependencies=["numpy"])},
        )
        captured: dict[str, object] = {}

        def fake_resolve_lockfile(deps, pyodide_ver, lock_path, modules_dir, **kwargs):
            captured["deps"] = deps
            captured["worker_deps"] = kwargs.get("worker_dependencies")
            return Lockfile(pyodide_version=pyodide_ver), [], []

        with (
            patch("webcompy_cli._lock.get_params", return_value=("lock", {})),
            patch("webcompy_cli._lock.discover_config", return_value=cfg),
            patch("webcompy_cli._lock.ensure_webcompy_modules_dir"),
            patch("webcompy_cli._lock.resolve_lockfile", side_effect=fake_resolve_lockfile),
        ):
            lock_command()

        assert captured["deps"] == []
        assert captured["worker_deps"] == {"chart": ["numpy"]}

    def test_resolve_worker_dependencies_rejects_empty_key_even_with_app(self, tmp_path):
        from webcompy.app import WebComPyApp
        from webcompy.components import define_component
        from webcompy.elements import raw as html
        from webcompy.worker import WebWorker
        from webcompy_cli._lockfile_sync import resolve_worker_dependencies
        from webcompy_cli.config._build_config import WorkerBuildConfig

        @define_component()
        def EmptyKeyRoot(_ctx):
            return html.DIV({}, "ok")

        pkg_dir = tmp_path / "empty_key_app"
        pkg_dir.mkdir()
        (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
        app = WebComPyApp(root_component=EmptyKeyRoot)
        app.workers.register(WebWorker("chart", script="chart.py"))
        fake_mod = types.SimpleNamespace(__file__=str(pkg_dir / "app.py"), app=app)
        cfg = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={"   ": WorkerBuildConfig(dependencies=["numpy"])},
        )
        with pytest.raises(WebComPyCliException, match="non-empty strings"):
            resolve_worker_dependencies(cfg, app=app)


class TestWorkerExternalPackageLayout:
    def _make_app(self, app_dir, worker_name="chart", entrypoint=None, script="worker.py"):
        from webcompy.app import WebComPyApp
        from webcompy.components import define_component
        from webcompy.elements import raw as html
        from webcompy.worker import WebWorker

        @define_component()
        def LayoutRoot(_ctx):
            return html.DIV({}, "ok")

        app_dir.mkdir(parents=True, exist_ok=True)
        (app_dir / "__init__.py").write_text("", encoding="utf-8")
        app = WebComPyApp(root_component=LayoutRoot)
        if entrypoint is not None:
            app.workers.register(WebWorker(worker_name, entrypoint=entrypoint))
        else:
            app.workers.register(WebWorker(worker_name, script=script))
        fake_mod = types.SimpleNamespace(__file__=str(app_dir / "app.py"), app=app)
        return app, fake_mod

    def test_discovers_direct_src_and_flat_layouts(self, tmp_path):
        from webcompy_cli._lockfile_sync import resolve_worker_package_layouts
        from webcompy_cli.config._build_config import WorkerBuildConfig

        app_dir = tmp_path / "workspace" / "main_app"
        app, fake_mod = self._make_app(app_dir, worker_name="direct", entrypoint="ext_direct.entry:worker")
        from webcompy.worker import WebWorker

        app.workers.register(WebWorker("src_w", entrypoint="ext_src.entry:worker"))
        app.workers.register(WebWorker("flat_w", entrypoint="ext_flat.entry:worker"))

        # Direct package with workspace pyproject.toml in ancestor (must NOT be stolen)
        (tmp_path / "workspace" / "pyproject.toml").write_text('[project]\nname = "ws"\ndependencies = ["rich"]\n')
        direct_dir = tmp_path / "workspace" / "ext_direct"
        direct_dir.mkdir()
        (direct_dir / "__init__.py").write_text("", encoding="utf-8")

        # Direct package inside isolated src/ project root (SHOULD find enclosing pyproject.toml)
        isolated_root = tmp_path / "isolated_proj"
        (isolated_root / "src" / "ext_src").mkdir(parents=True)
        (isolated_root / "src" / "ext_src" / "__init__.py").write_text("", encoding="utf-8")
        (isolated_root / "pyproject.toml").write_text('[project]\nname = "ext-src"\n')

        # Flat layout with tests/ ignored
        flat_root = tmp_path / "flat_proj"
        (flat_root / "ext_flat").mkdir(parents=True)
        (flat_root / "ext_flat" / "__init__.py").write_text("", encoding="utf-8")
        (flat_root / "tests").mkdir()
        (flat_root / "tests" / "__init__.py").write_text("", encoding="utf-8")
        (flat_root / "pyproject.toml").write_text('[project]\nname = "ext-flat"\n')

        cfg = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={
                "direct": WorkerBuildConfig(package_path="../ext_direct"),
                "src_w": WorkerBuildConfig(package_path=isolated_root),
                "flat_w": WorkerBuildConfig(package_path=flat_root),
            },
        )
        layouts = resolve_worker_package_layouts(cfg, app=app)
        assert layouts["direct"].pkg_name == "ext_direct"
        assert layouts["direct"].pkg_dir == direct_dir.resolve()
        assert layouts["direct"].pyproject_path is None

        assert layouts["src_w"].pkg_name == "ext_src"
        assert layouts["src_w"].pkg_dir == (isolated_root / "src" / "ext_src").resolve()
        assert layouts["src_w"].pyproject_path == (isolated_root / "pyproject.toml").resolve()

        assert layouts["flat_w"].pkg_name == "ext_flat"
        assert layouts["flat_w"].pkg_dir == (flat_root / "ext_flat").resolve()
        assert layouts["flat_w"].pyproject_path == (flat_root / "pyproject.toml").resolve()

    def test_disambiguates_multiple_packages_by_entrypoint_and_project_name(self, tmp_path):
        from webcompy_cli._lockfile_sync import resolve_worker_package_layouts
        from webcompy_cli.config._build_config import WorkerBuildConfig

        app_dir = tmp_path / "main_app"
        multi_root = tmp_path / "multi_worker"
        (multi_root / "src" / "alpha_pkg").mkdir(parents=True)
        (multi_root / "src" / "alpha_pkg" / "__init__.py").write_text("", encoding="utf-8")
        (multi_root / "src" / "beta_pkg").mkdir(parents=True)
        (multi_root / "src" / "beta_pkg" / "__init__.py").write_text("", encoding="utf-8")
        (multi_root / "pyproject.toml").write_text('[project]\nname = "beta-pkg"\n')

        # Disambiguate by entrypoint
        app1, mod1 = self._make_app(app_dir, worker_name="chart", entrypoint="alpha_pkg.worker:w")
        cfg1 = WebComPyBuildConfig(mod1, dependencies=[], workers={"chart": WorkerBuildConfig(package_path=multi_root)})
        layouts1 = resolve_worker_package_layouts(cfg1, app=app1)
        assert layouts1["chart"].pkg_name == "alpha_pkg"

        # Disambiguate by [project].name when entrypoint uses script instead
        app2, mod2 = self._make_app(app_dir, worker_name="chart", script="chart.py")
        cfg2 = WebComPyBuildConfig(mod2, dependencies=[], workers={"chart": WorkerBuildConfig(package_path=multi_root)})
        layouts2 = resolve_worker_package_layouts(cfg2, app=app2)
        assert layouts2["chart"].pkg_name == "beta_pkg"

        # Reject ambiguous when neither disambiguates
        (multi_root / "pyproject.toml").unlink()
        with pytest.raises(WebComPyCliException, match="multiple ambiguous packages"):
            resolve_worker_package_layouts(cfg2, app=app2)

    def test_rejects_overlap_reserved_names_and_native_binaries(self, tmp_path):
        from webcompy_cli._lockfile_sync import resolve_worker_package_layouts
        from webcompy_cli.config._build_config import WorkerBuildConfig

        ws = tmp_path / "ws"
        app_dir = ws / "main_app"
        app, fake_mod = self._make_app(app_dir, worker_name="chart", entrypoint="ext.w:worker")

        # 1. Self / child / parent overlap with app_package_path
        child_dir = app_dir / "nested_worker"
        child_dir.mkdir(parents=True)
        (child_dir / "__init__.py").write_text("", encoding="utf-8")
        for bad_path in [".", "./nested_worker", ".."]:
            cfg = WebComPyBuildConfig(
                cast("Any", fake_mod),
                dependencies=[],
                workers={"chart": WorkerBuildConfig(package_path=bad_path)},
            )
            with pytest.raises(WebComPyCliException, match="overlaps"):
                resolve_worker_package_layouts(cfg, app=app)

        # 2. Collision with "webcompy"
        wc_dir = tmp_path / "webcompy"
        wc_dir.mkdir()
        (wc_dir / "__init__.py").write_text("", encoding="utf-8")
        cfg_wc = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={"chart": WorkerBuildConfig(package_path=wc_dir)},
        )
        with pytest.raises(WebComPyCliException, match="collides"):
            resolve_worker_package_layouts(cfg_wc, app=app)

        # 3. Collision with main app_package_path.name
        dup_app_dir = tmp_path / "other" / "main_app"
        dup_app_dir.mkdir(parents=True)
        (dup_app_dir / "__init__.py").write_text("", encoding="utf-8")
        cfg_dup = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={"chart": WorkerBuildConfig(package_path=dup_app_dir)},
        )
        with pytest.raises(WebComPyCliException, match="collides"):
            resolve_worker_package_layouts(cfg_dup, app=app)

        # 4. Native extension rejection (.so / .pyd / .dylib)
        native_dir = tmp_path / "native_ext"
        native_dir.mkdir()
        (native_dir / "__init__.py").write_text("", encoding="utf-8")
        (native_dir / "_fast.cpython-312-x86_64-linux-gnu.so").write_bytes(b"\x7fELF")
        cfg_native = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={"chart": WorkerBuildConfig(package_path=native_dir)},
        )
        with pytest.raises(WebComPyCliException, match="pure Python"):
            resolve_worker_package_layouts(cfg_native, app=app)


class TestWorkerExternalPackageDependenciesAndSync:
    def _make_app(self, app_dir, worker_name="chart", entrypoint="ext_chart.worker:worker"):
        from webcompy.app import WebComPyApp
        from webcompy.components import define_component
        from webcompy.elements import raw as html
        from webcompy.worker import WebWorker

        @define_component()
        def ExtDepRoot(_ctx):
            return html.DIV({}, "ok")

        app_dir.mkdir(parents=True, exist_ok=True)
        (app_dir / "__init__.py").write_text("", encoding="utf-8")
        app = WebComPyApp(root_component=ExtDepRoot)
        app.workers.register(WebWorker(worker_name, entrypoint=entrypoint))
        fake_mod = types.SimpleNamespace(__file__=str(app_dir / "app.py"), app=app)
        return app, fake_mod

    def test_resolves_worker_pyproject_default_group_override_and_filtering(self, tmp_path):
        from webcompy_cli._lockfile_sync import resolve_worker_dependencies
        from webcompy_cli.config._build_config import WorkerBuildConfig

        app_dir = tmp_path / "my_main_app"
        app, fake_mod = self._make_app(app_dir, worker_name="chart", entrypoint="ext_chart.worker:worker")

        ext_root = tmp_path / "ext_worker_proj"
        (ext_root / "src" / "ext_chart").mkdir(parents=True)
        (ext_root / "src" / "ext_chart" / "__init__.py").write_text("", encoding="utf-8")
        (ext_root / "pyproject.toml").write_text(
            '[project]\nname = "ext-chart-dist"\nversion = "0.1.0"\n'
            'dependencies = ["webcompy>=0.0.16", "my-main-app", "ext_chart", "ext-chart-dist", "shared-contracts>=0.1", "numpy>=2.0"]\n\n'
            '[project.optional-dependencies]\nbrowser = ["webcompy", "scipy>=1.14", "pandas==2.2.0"]\n',
            encoding="utf-8",
        )

        # Default [project.dependencies] with automatic filtering
        cfg_default = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={"chart": WorkerBuildConfig(package_path="../ext_worker_proj")},
        )
        assert resolve_worker_dependencies(cfg_default, app=app) == {
            "chart": ["shared-contracts", "numpy"],
        }

        # Optional group [project.optional-dependencies.browser] from worker pyproject.toml
        cfg_group = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={"chart": WorkerBuildConfig(package_path="../ext_worker_proj", dependencies_from="browser")},
        )
        assert resolve_worker_dependencies(cfg_group, app=app) == {
            "chart": ["scipy", "pandas"],
        }

        # Explicit dependencies override worker pyproject.toml
        cfg_override = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={"chart": WorkerBuildConfig(package_path="../ext_worker_proj", dependencies=["matplotlib"])},
        )
        assert resolve_worker_dependencies(cfg_override, app=app) == {"chart": ["matplotlib"]}

        # Missing optional group fails fast
        cfg_bad_group = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={"chart": WorkerBuildConfig(package_path="../ext_worker_proj", dependencies_from="missing")},
        )
        with pytest.raises(WebComPyCliException, match="missing"):
            resolve_worker_dependencies(cfg_bad_group, app=app)

        # Missing pyproject.toml with dependencies_from fails fast, while default resolves to []
        (ext_root / "pyproject.toml").unlink()
        with pytest.raises(WebComPyCliException, match=r"No pyproject\.toml"):
            resolve_worker_dependencies(cfg_group, app=app)
        assert resolve_worker_dependencies(cfg_default, app=app) == {"chart": []}

    def test_sync_and_lock_command_use_external_worker_pyproject(self, tmp_path):
        from webcompy_cli._lock import lock_command
        from webcompy_cli._lockfile import WorkerLockEntry, save_lockfile
        from webcompy_cli._lockfile_sync import resolve_worker_package_layouts, sync
        from webcompy_cli.config._build_config import WorkerBuildConfig

        app_dir = tmp_path / "sync_main_app"
        app, fake_mod = self._make_app(app_dir, worker_name="chart", entrypoint="ext_chart.worker:worker")

        ext_root = tmp_path / "ext_chart_proj"
        (ext_root / "src" / "ext_chart").mkdir(parents=True)
        (ext_root / "src" / "ext_chart" / "__init__.py").write_text("", encoding="utf-8")
        (ext_root / "pyproject.toml").write_text(
            '[project]\nname = "ext-chart"\ndependencies = ["webcompy", "sync-main-app", "numpy==2.4.3", "cycler==0.12.1"]\n\n'
            '[project.optional-dependencies]\nbrowser = ["webcompy", "numpy==2.4.3"]\n',
            encoding="utf-8",
        )

        lockfile = Lockfile(
            pyodide_version="314.0.3",
            workers={
                "chart": WorkerLockEntry(
                    wasm_packages={
                        "numpy": WasmPackageEntry(version="2.4.3", file_name="numpy.whl", source="explicit"),
                    },
                    pure_python_packages={
                        "cycler": PurePythonPackageEntry(version="0.12.1", source="explicit", in_pyodide_cdn=True),
                    },
                )
            },
        )
        cfg = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={"chart": WorkerBuildConfig(package_path="../ext_chart_proj")},
        )
        layouts = resolve_worker_package_layouts(cfg, app=app)
        lines = sync(
            lockfile,
            app_dir,
            worker_configs=cfg.workers,
            worker_layouts=layouts,
            app_package_path=cfg.app_package_path,
        )
        report = "\n".join(lines)
        assert "✓ numpy: 2.4.3 (matches)" in report
        assert "✓ cycler: 0.12.1 (matches)" in report
        assert "webcompy:" not in report
        assert "sync-main-app:" not in report
        assert "No requirements.txt or pyproject.toml found" not in report

        # End-to-end lock_command --sync without main pyproject.toml
        save_lockfile(lockfile, app_dir / "webcompy-lock.json")
        cfg_opt = WebComPyBuildConfig(
            cast("Any", fake_mod),
            dependencies=[],
            workers={"chart": WorkerBuildConfig(package_path="../ext_chart_proj", dependencies_from="browser")},
        )
        printed: list[str] = []
        with (
            patch("webcompy_cli._lock.get_params", return_value=("lock", {"sync": True})),
            patch("webcompy_cli._lock.discover_config", return_value=cfg_opt),
            patch("builtins.print", side_effect=lambda *args, **kwargs: printed.append(" ".join(map(str, args)))),
        ):
            lock_command()
        cli_report = "\n".join(printed)
        assert "optional-dependencies.browser" in cli_report
        assert "✓ numpy: 2.4.3 (matches)" in cli_report
        assert "cycler" not in cli_report
