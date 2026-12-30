from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

import webcompy_cli._dependency_resolver as dependency_resolver
from webcompy_cli._wheel_builder import make_worker_deps_zip, make_worker_webcompy_zip


def _worker_imports_ui_or_flow(entry: Path, search_roots: tuple[Path, ...]) -> bool:
    checker = getattr(
        dependency_resolver,
        "worker_imports_webcompy_ui_or_flow",
        dependency_resolver.worker_imports_webcompy_ui,
    )
    return bool(checker(entry, search_roots=search_roots))


def _create_fake_webcompy_package(root: Path) -> Path:
    pkg = root / "webcompy"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    for sub_name in ("data", "flow", "ui"):
        sub = pkg / sub_name
        sub.mkdir()
        (sub / "__init__.py").write_text("", encoding="utf-8")
        (sub / "core.py").write_text("X = 1\n", encoding="utf-8")
    return pkg


def _zip_names(zip_path: Path) -> set[str]:
    with zipfile.ZipFile(zip_path) as zf:
        return set(zf.namelist())


class TestWorkerImportsWebcompyUiOrFlow:
    def test_data_only_worker_returns_false(self, tmp_path: Path) -> None:
        entry = tmp_path / "db_worker.py"
        entry.write_text(
            "import webcompy\nfrom webcompy.data import SqliteWorkerConnection\n",
            encoding="utf-8",
        )
        assert _worker_imports_ui_or_flow(entry, (tmp_path,)) is False

    @pytest.mark.parametrize(
        "import_stmt",
        [
            "import webcompy.flow",
            "from webcompy.flow import define_flow_component",
            "from webcompy import flow",
            "from webcompy import *",
            "import webcompy.ui",
        ],
    )
    def test_direct_import_forms_return_true(self, tmp_path: Path, import_stmt: str) -> None:
        entry = tmp_path / "flow_worker.py"
        entry.write_text(f"{import_stmt}\n", encoding="utf-8")
        assert _worker_imports_ui_or_flow(entry, (tmp_path,)) is True

    def test_transitive_local_helper_importing_flow_returns_true(self, tmp_path: Path) -> None:
        pkg = tmp_path / "my_app"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "helper.py").write_text("from webcompy.flow import define_flow_component\n", encoding="utf-8")
        (pkg / "rel_worker.py").write_text("from .helper import define_flow_component\n", encoding="utf-8")
        (pkg / "abs_worker.py").write_text("from my_app.helper import define_flow_component\n", encoding="utf-8")

        assert _worker_imports_ui_or_flow(pkg / "rel_worker.py", (tmp_path,)) is True
        assert _worker_imports_ui_or_flow(pkg / "abs_worker.py", (tmp_path,)) is True


class TestWorkerFlowPruningArchives:
    def test_make_worker_webcompy_zip_without_ui_excludes_ui_and_flow_but_keeps_data(self, tmp_path: Path) -> None:
        webcompy_pkg = _create_fake_webcompy_package(tmp_path / "src")
        dest = tmp_path / "pruned"
        dest.mkdir()

        pruned_zip = make_worker_webcompy_zip(webcompy_pkg, dest, include_ui=False)

        names = _zip_names(pruned_zip)
        assert "webcompy/data/__init__.py" in names
        assert not any(name.startswith("webcompy/ui/") for name in names)
        assert not any(name.startswith("webcompy/flow/") for name in names)

    def test_make_worker_webcompy_zip_with_ui_keeps_ui_and_flow(self, tmp_path: Path) -> None:
        webcompy_pkg = _create_fake_webcompy_package(tmp_path / "src")
        dest = tmp_path / "full"
        dest.mkdir()

        full_zip = make_worker_webcompy_zip(webcompy_pkg, dest, include_ui=True)

        names = _zip_names(full_zip)
        assert "webcompy/data/__init__.py" in names
        assert "webcompy/ui/__init__.py" in names
        assert "webcompy/flow/__init__.py" in names

    def test_make_worker_deps_zip_can_exclude_webcompy_ui_and_flow(self, tmp_path: Path) -> None:
        webcompy_pkg = _create_fake_webcompy_package(tmp_path / "src")
        dest = tmp_path / "out"
        dest.mkdir()

        w_zip = make_worker_deps_zip(
            dest,
            "data_worker",
            [("webcompy", webcompy_pkg)],
            exclude_webcompy_ui=True,
        )

        assert w_zip is not None
        names = _zip_names(w_zip)
        assert "webcompy/data/__init__.py" in names
        assert not any(name.startswith("webcompy/ui/") for name in names)
        assert not any(name.startswith("webcompy/flow/") for name in names)
