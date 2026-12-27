from __future__ import annotations

import pytest

from webcompy_cli._dependency_resolver import (
    PackageKind,
    _classify_from_pyodide_lock,
    _find_package_dir,
    _is_pure_python_package,
    _resolve_transitive_deps_via_pyodide_lock,
    classify_dependencies,
)


class TestPackageKind:
    def test_enum_values(self):
        assert PackageKind.WASM.value == "wasm"
        assert PackageKind.CDN_PURE_PYTHON.value == "cdn_pure_python"
        assert PackageKind.LOCAL_PURE_PYTHON.value == "local_pure_python"

    def test_mutually_exclusive(self):
        kinds = {PackageKind.WASM, PackageKind.CDN_PURE_PYTHON, PackageKind.LOCAL_PURE_PYTHON}
        assert len(kinds) == 3


class TestClassifyFromPyodideLock:
    def test_wasm32_filename_classified_as_wasm(self):
        lock = {
            "packages": {
                "numpy": {
                    "version": "2.2.5",
                    "file_name": "numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
                    "package_type": "package",
                    "depends": [],
                    "sha256": "abc123",
                },
            }
        }
        assert _classify_from_pyodide_lock("numpy", lock) == PackageKind.WASM

    def test_pure_python_filename_classified_as_cdn(self):
        lock = {
            "packages": {
                "packaging": {
                    "version": "24.2",
                    "file_name": "packaging-24.2-py3-none-any.whl",
                    "package_type": "package",
                    "depends": [],
                    "sha256": "def456",
                },
            }
        }
        assert _classify_from_pyodide_lock("packaging", lock) == PackageKind.CDN_PURE_PYTHON

    def test_package_not_in_lock(self):
        lock = {"packages": {}}
        assert _classify_from_pyodide_lock("nonexistent", lock) is None

    def test_package_type_ignored_when_wasm32_in_filename(self):
        lock = {
            "packages": {
                "numpy": {
                    "version": "2.2.5",
                    "file_name": "numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
                    "package_type": "package",
                    "depends": [],
                    "sha256": "abc123",
                },
            }
        }
        assert _classify_from_pyodide_lock("numpy", lock) == PackageKind.WASM

    def test_no_package_type_field_uses_filename(self):
        lock = {
            "packages": {
                "numpy": {
                    "version": "2.2.5",
                    "file_name": "numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
                    "depends": [],
                    "sha256": "abc123",
                },
            }
        }
        assert _classify_from_pyodide_lock("numpy", lock) == PackageKind.WASM

    def test_shared_library_package_type_with_wasm32_filename(self):
        lock = {
            "packages": {
                "numpy": {
                    "version": "2.2.5",
                    "file_name": "numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
                    "package_type": "shared_library",
                    "depends": [],
                    "sha256": "abc123",
                },
            }
        }
        assert _classify_from_pyodide_lock("numpy", lock) == PackageKind.WASM


class TestIsPurePythonPackage:
    def test_pure_python_package(self, tmp_path):
        pkg_dir = tmp_path / "myapp"
        pkg_dir.mkdir()
        (pkg_dir / "__init__.py").write_text("")
        (pkg_dir / "mod.py").write_text("x = 1")
        assert _is_pure_python_package(pkg_dir) is True

    def test_package_with_so_file(self, tmp_path):
        pkg_dir = tmp_path / "myapp"
        pkg_dir.mkdir()
        (pkg_dir / "__init__.py").write_text("")
        (pkg_dir / "native.so").write_bytes(b"\x00")
        assert _is_pure_python_package(pkg_dir) is False

    def test_package_with_pyd_file(self, tmp_path):
        pkg_dir = tmp_path / "myapp"
        pkg_dir.mkdir()
        (pkg_dir / "__init__.py").write_text("")
        (pkg_dir / "native.pyd").write_bytes(b"\x00")
        assert _is_pure_python_package(pkg_dir) is False

    def test_package_with_dylib_file(self, tmp_path):
        pkg_dir = tmp_path / "myapp"
        pkg_dir.mkdir()
        (pkg_dir / "__init__.py").write_text("")
        (pkg_dir / "native.dylib").write_bytes(b"\x00")
        assert _is_pure_python_package(pkg_dir) is False

    def test_nested_so_file(self, tmp_path):
        pkg_dir = tmp_path / "myapp"
        pkg_dir.mkdir()
        sub = pkg_dir / "sub"
        sub.mkdir()
        (sub / "__init__.py").write_text("")
        (sub / "ext.so").write_bytes(b"\x00")
        assert _is_pure_python_package(pkg_dir) is False

    def test_single_file_py_and_so_files(self, tmp_path):
        py_file = tmp_path / "solo_pure_mod.py"
        py_file.write_text("X = 1\n", encoding="utf-8")
        so_file = tmp_path / "ext_mod.cpython-314-linux.so"
        so_file.write_bytes(b"\x00")
        assert _is_pure_python_package(py_file) is True
        assert _is_pure_python_package(so_file) is False


class TestFindPackageDir:
    def test_find_installed_package(self):
        result = _find_package_dir("webcompy")
        assert result is not None
        assert result.is_dir()
        assert (result / "__init__.py").exists()

    def test_find_single_file_module_ignores_sibling_so(self, tmp_path, monkeypatch):
        site_dir = tmp_path / "shared_site"
        site_dir.mkdir()
        mod_file = site_dir / "solo_pure_test_mod.py"
        mod_file.write_text("VAL = 1\n", encoding="utf-8")
        sibling_ext = site_dir / "other_native.so"
        sibling_ext.write_bytes(b"\x00")
        monkeypatch.syspath_prepend(str(site_dir))

        found = _find_package_dir("solo_pure_test_mod")
        assert found == mod_file
        assert found is not None
        assert _is_pure_python_package(found) is True

        classified, errors, _warnings = classify_dependencies(["solo_pure_test_mod"], {"packages": {}})
        assert not errors
        assert len(classified) == 1
        assert classified[0].kind == PackageKind.LOCAL_PURE_PYTHON
        assert classified[0].pkg_dir == mod_file

    def test_find_nonexistent_package(self):
        result = _find_package_dir("nonexistent_package_xyz_12345")
        assert result is None


class TestResolveTransitiveDepsViaPyodideLock:
    def test_direct_deps(self):
        lock = {
            "packages": {
                "numpy": {"version": "2.2.5", "depends": []},
                "httpx": {"version": "0.28.1", "depends": ["httpcore", "sniffio"]},
                "httpcore": {"version": "1.0.7", "depends": []},
                "sniffio": {"version": "1.3.1", "depends": []},
            }
        }
        result = _resolve_transitive_deps_via_pyodide_lock("httpx", lock)
        assert "httpcore" in result
        assert "sniffio" in result

    def test_nested_deps(self):
        lock = {
            "packages": {
                "a": {"version": "1.0", "depends": ["b"]},
                "b": {"version": "1.0", "depends": ["c"]},
                "c": {"version": "1.0", "depends": []},
            }
        }
        result = _resolve_transitive_deps_via_pyodide_lock("a", lock)
        assert "b" in result
        assert "c" in result

    def test_package_not_in_lock(self):
        lock = {"packages": {}}
        result = _resolve_transitive_deps_via_pyodide_lock("nonexistent", lock)
        assert len(result) == 0


class TestClassifyDependencies:
    def test_wasm_package_classified_correctly(self):
        lock = {
            "packages": {
                "numpy": {
                    "version": "2.2.5",
                    "file_name": "numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
                    "package_type": "package",
                    "depends": [],
                    "sha256": "abc123",
                },
            }
        }
        classified, errors, _warnings = classify_dependencies(["numpy"], lock)
        assert len(errors) == 0
        numpy_dep = next(d for d in classified if d.name == "numpy")
        assert numpy_dep.kind == PackageKind.WASM
        assert numpy_dep.source == "explicit"
        assert numpy_dep.kind != PackageKind.LOCAL_PURE_PYTHON
        assert numpy_dep.pyodide_file_name == "numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl"
        assert numpy_dep.pyodide_sha256 == "abc123"

    def test_pure_python_in_pyodide_cdn(self):
        lock = {
            "packages": {
                "httpx": {
                    "version": "0.28.1",
                    "file_name": "httpx-0.28.1-py3-none-any.whl",
                    "depends": [],
                    "sha256": "def456",
                    "package_type": "package",
                },
            }
        }
        classified, _errors, _warnings = classify_dependencies(["httpx"], lock)
        httpx_dep = next(d for d in classified if d.name == "httpx")
        assert httpx_dep.kind == PackageKind.CDN_PURE_PYTHON
        assert httpx_dep.source == "explicit"
        assert httpx_dep.pyodide_file_name == "httpx-0.28.1-py3-none-any.whl"
        assert httpx_dep.pyodide_sha256 == "def456"

    def test_local_pure_python_classified_correctly(self):
        lock = {"packages": {}}
        classified, _errors, _warnings = classify_dependencies(["webcompy"], lock)
        wc_dep = next(d for d in classified if d.name == "webcompy")
        assert wc_dep.source == "explicit"
        assert wc_dep.kind == PackageKind.LOCAL_PURE_PYTHON
        assert wc_dep.pyodide_file_name is None
        assert wc_dep.pyodide_sha256 is None

    def test_missing_package_produces_error(self):
        lock = {"packages": {}}
        _classified, errors, _warnings = classify_dependencies(["nonexistent_package_xyz_12345"], lock)
        assert len(errors) > 0
        assert any("nonexistent_package_xyz_12345" in e for e in errors)

    def test_transitive_pure_python_in_pyodide_cdn(self):
        lock = {
            "packages": {
                "numpy": {
                    "version": "2.2.5",
                    "file_name": "numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
                    "package_type": "package",
                    "depends": ["packaging"],
                    "sha256": "abc123",
                },
                "packaging": {
                    "version": "24.2",
                    "file_name": "packaging-24.2-py3-none-any.whl",
                    "depends": [],
                    "sha256": "def456",
                },
            }
        }
        classified, errors, _warnings = classify_dependencies(["numpy"], lock)
        assert len(errors) == 0
        packaging_dep = next(d for d in classified if d.name == "packaging")
        assert packaging_dep.source == "transitive"
        assert packaging_dep.kind != PackageKind.LOCAL_PURE_PYTHON
        assert packaging_dep.pyodide_file_name == "packaging-24.2-py3-none-any.whl"

    def test_regression_numpy_with_package_type_package(self):
        lock = {
            "packages": {
                "numpy": {
                    "version": "2.2.5",
                    "file_name": "numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
                    "package_type": "package",
                    "depends": [],
                    "sha256": "abc123",
                },
            }
        }
        classified, errors, _warnings = classify_dependencies(["numpy"], lock)
        assert len(errors) == 0
        numpy_dep = next(d for d in classified if d.name == "numpy")
        assert numpy_dep.kind == PackageKind.WASM

    def test_wasm_detection_without_package_type(self):
        lock = {
            "packages": {
                "numpy": {
                    "version": "2.2.5",
                    "file_name": "numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
                    "depends": [],
                    "sha256": "abc123",
                },
            }
        }
        classified, errors, _warnings = classify_dependencies(["numpy"], lock)
        assert len(errors) == 0
        numpy_dep = next(d for d in classified if d.name == "numpy")
        assert numpy_dep.kind == PackageKind.WASM

    def test_cpython_module_detected_as_wasm(self):
        lock = {
            "packages": {
                "ssl": {
                    "version": "1.0",
                    "file_name": "ssl-1.0-cp313-cp313-pyodide_2025_0_wasm32.whl",
                    "package_type": "cpython_module",
                    "depends": [],
                    "sha256": "abc123",
                },
            }
        }
        classified, errors, _warnings = classify_dependencies(["ssl"], lock)
        assert len(errors) == 0
        ssl_dep = next(d for d in classified if d.name == "ssl")
        assert ssl_dep.kind == PackageKind.WASM

    def test_transitive_wasm_package(self):
        lock = {
            "packages": {
                "matplotlib": {
                    "version": "3.8.4",
                    "file_name": "matplotlib-3.8.4-cp313-cp313-pyodide_2025_0_wasm32.whl",
                    "package_type": "package",
                    "depends": ["numpy"],
                    "sha256": "mat123",
                },
                "numpy": {
                    "version": "2.2.5",
                    "file_name": "numpy-2.2.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
                    "package_type": "package",
                    "depends": [],
                    "sha256": "np123",
                },
            }
        }
        classified, errors, _warnings = classify_dependencies(["matplotlib"], lock)
        assert len(errors) == 0
        numpy_dep = next(d for d in classified if d.name == "numpy")
        assert numpy_dep.kind == PackageKind.WASM
        assert numpy_dep.source == "transitive"


class TestClassifyWorkerDependencies:
    def test_worker_packages_classified_independently(self):
        from webcompy_cli._dependency_resolver import classify_worker_dependencies

        lock = {
            "packages": {
                "numpy": {
                    "version": "2.2.5",
                    "file_name": "numpy-2.2.5-cp314-cp314-pyodide_314_wasm32.whl",
                    "depends": [],
                    "sha256": "np123",
                },
                "packaging": {
                    "version": "26.1",
                    "file_name": "packaging-26.1-py3-none-any.whl",
                    "depends": [],
                    "sha256": "pk123",
                },
            }
        }
        main_classified, main_errors, _ = classify_dependencies([], lock)
        worker_classified, worker_errors, _ = classify_worker_dependencies(
            {"chart": ["numpy", "packaging"], "idle": []},
            lock,
        )
        assert main_classified == []
        assert main_errors == []
        assert worker_errors == []
        assert set(worker_classified.keys()) == {"chart"}
        kinds = {d.name: d.kind for d in worker_classified["chart"]}
        assert kinds == {"numpy": PackageKind.WASM, "packaging": PackageKind.CDN_PURE_PYTHON}

    def test_worker_missing_package_tags_worker_name(self):
        from webcompy_cli._dependency_resolver import classify_worker_dependencies

        lock = {"packages": {}}
        _, errors, _ = classify_worker_dependencies({"analytics": ["nonexistent_worker_pkg_xyz"]}, lock)
        assert len(errors) == 1
        assert "[worker 'analytics']" in errors[0]

    @pytest.mark.parametrize(
        "server_pkg",
        [
            "webcompy-server",
            "webcompy_server",
            "webcompy.server",
            "webcompy-server[arrow]",
            "webcompy-server>=0.0.21",
            "webcompy-cli",
            "webcompy_testing",
        ],
    )
    def test_server_only_workspace_packages_rejected_in_browser_and_worker(self, server_pkg: str):
        from webcompy_cli._dependency_resolver import classify_worker_dependencies

        lock = {"packages": {}}
        classified, errors, _ = classify_dependencies([server_pkg], lock)
        assert classified == []
        assert len(errors) == 1
        assert "server-only CPython package" in errors[0]
        assert "webcompy.data" in errors[0]
        assert "webcompy-data" not in errors[0]

        w_classified, w_errors, _ = classify_worker_dependencies({"db": [server_pkg]}, lock)
        assert w_classified == {"db": []}
        assert len(w_errors) == 1
        assert "[worker 'db']" in w_errors[0]
        assert "webcompy.data" in w_errors[0]

    def test_webcompy_core_not_rejected_as_server_only(self):
        lock = {"packages": {}}
        _classified, errors, _ = classify_dependencies(["webcompy"], lock)
        assert all("server-only CPython package" not in e for e in errors)

    def test_transitive_server_only_package_rejected(self, tmp_path, monkeypatch):
        import importlib.metadata

        pkg_dir = tmp_path / "wrapper_pkg"
        pkg_dir.mkdir()
        (pkg_dir / "__init__.py").write_text("", encoding="utf-8")

        monkeypatch.setattr(
            "webcompy_cli._dependency_resolver._find_package_dir",
            lambda name: pkg_dir if name == "wrapper_pkg" else None,
        )
        monkeypatch.setattr(
            "webcompy_cli._dependency_resolver._get_package_version",
            lambda name: "1.0.0" if name == "wrapper_pkg" else None,
        )
        monkeypatch.setattr(
            importlib.metadata,
            "requires",
            lambda name: ["webcompy-server>=0.0.21"] if name == "wrapper_pkg" else None,
        )

        lock = {"packages": {}}
        _classified, errors, _ = classify_dependencies(["wrapper_pkg"], lock)
        assert len(errors) == 1
        assert "server-only CPython package" in errors[0]
        assert "webcompy-server" in errors[0]
        assert "webcompy.data" in errors[0]


class TestWorkerImportsWebcompyUi:
    def test_non_ui_worker_returns_false(self, tmp_path):
        from webcompy_cli._dependency_resolver import worker_imports_webcompy_ui

        entry = tmp_path / "db_worker.py"
        entry.write_text(
            "import json\nimport webcompy\nfrom webcompy.data import SqliteWorkerConnection\nfrom webcompy.worker import WebWorker\n",
            encoding="utf-8",
        )
        assert worker_imports_webcompy_ui(entry, search_roots=(tmp_path,)) is False

    @pytest.mark.parametrize(
        "import_stmt",
        [
            "import webcompy.ui",
            "import webcompy.ui.theme",
            "from webcompy.ui import Button",
            "from webcompy.ui.theme import Theme",
            "from webcompy import ui",
            "from webcompy import data, ui as wc_ui",
            "from webcompy import *",
        ],
    )
    def test_direct_ui_import_forms_return_true(self, tmp_path, import_stmt: str):
        from webcompy_cli._dependency_resolver import worker_imports_webcompy_ui

        entry = tmp_path / "ui_worker.py"
        entry.write_text(f"{import_stmt}\n", encoding="utf-8")
        assert worker_imports_webcompy_ui(entry, search_roots=(tmp_path,)) is True

    def test_transitive_relative_and_absolute_local_imports(self, tmp_path):
        from webcompy_cli._dependency_resolver import worker_imports_webcompy_ui

        pkg = tmp_path / "my_app"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "leaf.py").write_text("from webcompy.ui import Button\n", encoding="utf-8")
        (pkg / "rel_mid.py").write_text("from .leaf import Button\n", encoding="utf-8")
        (pkg / "rel_worker.py").write_text("from .rel_mid import Button\n", encoding="utf-8")
        (pkg / "abs_worker.py").write_text("from my_app.leaf import Button\n", encoding="utf-8")

        assert worker_imports_webcompy_ui(pkg / "rel_worker.py", search_roots=(tmp_path,)) is True
        assert worker_imports_webcompy_ui(pkg / "abs_worker.py", search_roots=(tmp_path,)) is True

    def test_transitive_package_init_import(self, tmp_path):
        from webcompy_cli._dependency_resolver import worker_imports_webcompy_ui

        pkg = tmp_path / "my_app"
        sub = pkg / "helpers"
        sub.mkdir(parents=True)
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (sub / "__init__.py").write_text("from webcompy import ui\n", encoding="utf-8")
        (sub / "calc.py").write_text("X = 1\n", encoding="utf-8")
        entry = pkg / "worker.py"
        entry.write_text("from my_app.helpers.calc import X\n", encoding="utf-8")

        assert worker_imports_webcompy_ui(entry, search_roots=(tmp_path,)) is True

    def test_type_checking_and_false_guards_ignored(self, tmp_path):
        from webcompy_cli._dependency_resolver import worker_imports_webcompy_ui

        entry = tmp_path / "guarded_worker.py"
        entry.write_text(
            "import typing\n"
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            "    from webcompy.ui import Button\n"
            "if typing.TYPE_CHECKING:\n"
            "    import webcompy.ui.theme\n"
            "if False:\n"
            "    from webcompy import ui\n",
            encoding="utf-8",
        )
        assert worker_imports_webcompy_ui(entry, search_roots=(tmp_path,)) is False

    def test_else_branch_of_type_checking_is_inspected(self, tmp_path):
        from webcompy_cli._dependency_resolver import worker_imports_webcompy_ui

        entry = tmp_path / "else_worker.py"
        entry.write_text(
            "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    pass\nelse:\n    from webcompy.ui import Button\n",
            encoding="utf-8",
        )
        assert worker_imports_webcompy_ui(entry, search_roots=(tmp_path,)) is True

    def test_cyclic_local_imports_terminate_cleanly(self, tmp_path):
        from webcompy_cli._dependency_resolver import worker_imports_webcompy_ui

        pkg = tmp_path / "cyc"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "a.py").write_text("from .b import B\nA = 1\n", encoding="utf-8")
        (pkg / "b.py").write_text("from .a import A\nB = 2\n", encoding="utf-8")

        assert worker_imports_webcompy_ui(pkg / "a.py", search_roots=(tmp_path,)) is False

    def test_missing_or_syntax_error_source_is_conservative(self, tmp_path):
        from webcompy_cli._dependency_resolver import worker_imports_webcompy_ui

        missing = tmp_path / "does_not_exist.py"
        assert worker_imports_webcompy_ui(missing, search_roots=(tmp_path,)) is True

        broken = tmp_path / "broken.py"
        broken.write_text("def oops(:\n", encoding="utf-8")
        assert worker_imports_webcompy_ui(broken, search_roots=(tmp_path,)) is True
