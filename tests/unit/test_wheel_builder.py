import hashlib
import re
import zipfile
from typing import Any, cast

import pytest

from webcompy_cli._wheel_builder import (
    _collect_package_files,
    _discover_packages,
    _normalize_name,
    _sha256_b64,
    _write_metadata,
    _write_record,
    _write_wheel,
    get_wheel_filename,
    get_zip_filename,
    make_browser_webcompy_wheel,
    make_browser_webcompy_zip,
    make_bundled_wheel,
    make_webcompy_app_package,
    make_webcompy_app_zip,
    make_wheel,
    make_worker_deps_zip,
)


class TestDiscoverPackages:
    def test_simple_package(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        (pkg / "hello.py").write_text("print('hello')")
        result = _discover_packages(pkg)
        assert result == ["myapp"]

    def test_nested_packages(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        sub = pkg / "sub"
        sub.mkdir()
        (sub / "__init__.py").write_text("")
        (sub / "mod.py").write_text("")
        result = _discover_packages(pkg)
        assert "myapp" in result
        assert "myapp.sub" in result

    def test_excludes_pycache(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        cache = pkg / "__pycache__"
        cache.mkdir()
        (cache / "mod.cpython-312.pyc").write_text("")
        result = _discover_packages(pkg)
        assert result == ["myapp"]

    def test_non_package_dirs_excluded(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        data = pkg / "data"
        data.mkdir()
        (data / "file.json").write_text("{}")
        result = _discover_packages(pkg)
        assert result == ["myapp"]

    def test_single_file_module(self, tmp_path):
        extracted = tmp_path / "six"
        extracted.mkdir()
        (extracted / "six.py").write_text("import six")
        result = _discover_packages(extracted)
        assert result == ["six"]

    def test_single_file_module_coexists_with_directory_packages(self, tmp_path):
        six_dir = tmp_path / "six"
        six_dir.mkdir()
        (six_dir / "six.py").write_text("")
        dateutil_dir = tmp_path / "dateutil"
        dateutil_dir.mkdir()
        (dateutil_dir / "__init__.py").write_text("")
        assert _discover_packages(six_dir) == ["six"]
        assert _discover_packages(dateutil_dir) == ["dateutil"]


class TestCollectPackageFiles:
    def test_py_files_collected(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        (pkg / "mod.py").write_text("x = 1")
        packages = ["myapp"]
        files = _collect_package_files(pkg, packages)
        arcs = {arc for _, arc in files}
        assert "myapp/__init__.py" in arcs
        assert "myapp/mod.py" in arcs

    def test_pyi_and_typed_collected(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        (pkg / "mod.pyi").write_text("")
        (pkg / "py.typed").write_text("")
        files = _collect_package_files(pkg, ["myapp"])
        arcs = {arc for _, arc in files}
        assert "myapp/mod.pyi" in arcs
        assert "myapp/py.typed" in arcs

    def test_package_data_glob(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        data_dir = pkg / "data"
        data_dir.mkdir()
        (data_dir / "cities.json").write_text("[]")
        (data_dir / "config.toml").write_text("")
        files = _collect_package_files(pkg, ["myapp"], {"myapp": ["data/*.json"]})
        arcs = {arc for _, arc in files}
        assert "myapp/data/cities.json" in arcs
        assert "myapp/data/config.toml" not in arcs

    def test_no_package_data(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        data_dir = pkg / "data"
        data_dir.mkdir()
        (data_dir / "file.json").write_text("{}")
        files = _collect_package_files(pkg, ["myapp"])
        arcs = {arc for _, arc in files}
        assert "myapp/data/file.json" not in arcs

    def test_single_file_module(self, tmp_path):
        extracted = tmp_path / "six"
        extracted.mkdir()
        (extracted / "six.py").write_text("import six")
        files = _collect_package_files(extracted, ["six"])
        arcs = {arc for _, arc in files}
        assert arcs == {"six.py"}


class TestSha256B64:
    def test_basic_hash(self):
        data = b"hello world"
        expected = "sha256=" + __import__("base64").urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(
            b"="
        ).decode("ascii")
        assert _sha256_b64(data) == expected

    def test_empty_data(self):
        result = _sha256_b64(b"")
        assert result.startswith("sha256=")
        assert len(result) > 7


class TestWriteMetadata:
    def test_metadata_content(self):
        result = _write_metadata("myapp", "1.0.0")
        assert "Metadata-Version: 2.4" in result
        assert "Name: myapp" in result
        assert "Version: 1.0.0" in result


class TestWriteWheel:
    def test_wheel_content(self):
        result = _write_wheel()
        assert "Wheel-Version: 1.0" in result
        assert "Generator: webcompy" in result
        assert "Root-Is-Purelib: true" in result
        assert "Tag: py3-none-any" in result


class TestWriteRecord:
    def test_record_content(self):
        entries = [
            ("myapp/__init__.py", "sha256=abc123=", 50),
            ("myapp/mod.py", "sha256=def456=", 100),
        ]
        result = _write_record(entries, "myapp-1.0.0.dist-info")
        assert "myapp/__init__.py,sha256=abc123=,50" in result
        assert "myapp/mod.py,sha256=def456=,100" in result
        assert "myapp-1.0.0.dist-info/RECORD,," in result


class TestNormalizeName:
    def test_simple(self):
        assert _normalize_name("myapp") == "myapp"

    def test_underscores(self):
        assert _normalize_name("my_app") == "my_app"

    def test_dots(self):
        assert _normalize_name("my.app") == "my_app"

    def test_mixed_case(self):
        assert _normalize_name("MyApp") == "myapp"


class TestGetWheelFilename:
    def test_simple_name(self):
        assert get_wheel_filename("myapp", "1.0.0") == "myapp-1.0.0-py3-none-any.whl"

    def test_underscore_name(self):
        assert get_wheel_filename("my_app", "1.0.0") == "my_app-1.0.0-py3-none-any.whl"

    def test_mixed_case_name(self):
        assert get_wheel_filename("MyApp", "2.3.4") == "myapp-2.3.4-py3-none-any.whl"

    def test_dotted_name(self):
        assert get_wheel_filename("my.app", "1.0.0") == "my_app-1.0.0-py3-none-any.whl"

    def test_matches_make_wheel_output(self, tmp_path):
        pkg = tmp_path / "test_pkg"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_wheel("test_pkg", pkg, dest, "1.2.3")
        assert result.name == get_wheel_filename("test_pkg", "1.2.3")

    def test_matches_make_bundled_wheel_output(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "my_app"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_bundled_wheel(
            "my_app",
            [("webcompy", webcompy_pkg), ("my_app", app_pkg)],
            dest,
            "1.0.0",
        )
        assert result.name == get_wheel_filename("my_app", "1.0.0")


class TestMakeWheel:
    def test_creates_wheel_file(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("# init")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_wheel("myapp", pkg, dest, "1.0.0")
        assert result.exists()
        assert result.name == "myapp-1.0.0-py3-none-any.whl"

    def test_wheel_is_valid_zip(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("# init")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_wheel("myapp", pkg, dest, "1.0.0")
        assert zipfile.is_zipfile(result)

    def test_wheel_contains_dist_info(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("# init")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_wheel("myapp", pkg, dest, "1.0.0")
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            assert "myapp-1.0.0.dist-info/METADATA" in names
            assert "myapp-1.0.0.dist-info/WHEEL" in names
            assert "myapp-1.0.0.dist-info/RECORD" in names
            assert "myapp-1.0.0.dist-info/top_level.txt" in names

    def test_wheel_contains_source_files(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("# init")
        (pkg / "mod.py").write_text("x = 1")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_wheel("myapp", pkg, dest, "1.0.0")
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            assert "myapp/__init__.py" in names
            assert "myapp/mod.py" in names

    def test_wheel_with_package_data(self, tmp_path):
        pkg = tmp_path / "myapp"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("# init")
        data_dir = pkg / "data"
        data_dir.mkdir()
        (data_dir / "cities.json").write_text("[]")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_wheel("myapp", pkg, dest, "1.0.0", {"myapp": ["data/*.json"]})
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            assert "myapp/data/cities.json" in names


class TestMakeBundledWheel:
    def test_creates_bundled_wheel(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "app"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_bundled_wheel(
            "app",
            [("webcompy", webcompy_pkg), ("app", app_pkg)],
            dest,
            "1.0.0",
        )
        assert result.exists()
        assert result.name == "app-1.0.0-py3-none-any.whl"

    def test_bundled_wheel_contains_both_packages(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("# wc")
        app_pkg = tmp_path / "app"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("# app")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_bundled_wheel(
            "app",
            [("webcompy", webcompy_pkg), ("app", app_pkg)],
            dest,
            "1.0.0",
        )
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            assert "webcompy/__init__.py" in names
            assert "app/__init__.py" in names

    def test_bundled_wheel_top_level(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "app"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_bundled_wheel(
            "app",
            [("webcompy", webcompy_pkg), ("app", app_pkg)],
            dest,
            "1.0.0",
        )
        with zipfile.ZipFile(result) as zf:
            top_level = zf.read("app-1.0.0.dist-info/top_level.txt").decode()
            lines = top_level.strip().split("\n")
            assert "webcompy" in lines
            assert "app" in lines

    def test_bundled_wheel_underscore_name(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "my_app"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_bundled_wheel(
            "my_app",
            [("webcompy", webcompy_pkg), ("my_app", app_pkg)],
            dest,
            "2.0.0",
        )
        assert result.name == get_wheel_filename("my_app", "2.0.0")
        with zipfile.ZipFile(result) as zf:
            top_level = zf.read("my_app-2.0.0.dist-info/top_level.txt").decode()
            lines = top_level.strip().split("\n")
            assert "webcompy" in lines
            assert "my_app" in lines


class TestLegacyAssetsParameterRemoved:
    """The ``assets=`` parameter and the ``_assets_registry`` machinery are
    superseded by the ``ResourcePort`` mechanism. This class verifies the
    removal is complete.
    """

    def _setup(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()
        return dest, webcompy_pkg, app_pkg

    def test_assets_kwarg_raises_typeerror(self, tmp_path):
        dest, webcompy_pkg, app_pkg = self._setup(tmp_path)
        with pytest.raises(TypeError):
            cast("Any", make_webcompy_app_package)(
                dest,
                webcompy_pkg,
                app_pkg,
                "1.0.0",
                assets={"logo": "logo.png"},
            )

    def test_no_assets_registry_in_wheel(self, tmp_path):
        dest, webcompy_pkg, app_pkg = self._setup(tmp_path)
        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
        )
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            assert not any(n.endswith("_assets_registry.py") for n in names)


class TestContentHashWheel:
    def test_filename_contains_sha_hash(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
        )
        assert re.match(r"myapp-0\+sha\.[0-9a-f]{8}-py3-none-any\.whl", result.name), (
            f"Filename {result.name!r} does not match content-hash pattern"
        )

    def test_hash_changes_with_content(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()
        app1 = tmp_path / "app_v1"
        app1.mkdir()
        (app1 / "__init__.py").write_text("v1")
        result1 = make_webcompy_app_package(dest, webcompy_pkg, app1, "1.0.0")

        dest2 = tmp_path / "dist2"
        dest2.mkdir()
        app2 = tmp_path / "app_v2"
        app2.mkdir()
        (app2 / "__init__.py").write_text("v2")
        result2 = make_webcompy_app_package(dest2, webcompy_pkg, app2, "1.0.0")

        assert result1.name != result2.name

    def test_hash_is_deterministic(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("hello")

        hashes = set()
        for i in range(3):
            d = tmp_path / f"dist_{i}"
            d.mkdir()
            result = make_webcompy_app_package(d, webcompy_pkg, app_pkg, "1.0.0")
            hashes.add(result.name)

        assert len(hashes) == 1

    def test_hash_derived_from_wheel_bytes(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("hello")
        dest = tmp_path / "dist"
        dest.mkdir()

        result = make_webcompy_app_package(dest, webcompy_pkg, app_pkg, "1.0.0")

        with zipfile.ZipFile(result, "r") as zf:
            metadata_files = [n for n in zf.namelist() if n.endswith("/METADATA")]
            assert len(metadata_files) == 1
            metadata_content = zf.read(metadata_files[0]).decode("utf-8")
            assert "Version: 0+sha." in metadata_content

            dist_info_dirs = set(n.split("/")[0] for n in zf.namelist() if ".dist-info/" in n)
            assert len(dist_info_dirs) == 1
            assert dist_info_dirs.pop().startswith("myapp-0+sha.")


class TestMakeWebcompyAppPackageDoesNotExcludeCli:
    def test_includes_cli_directory(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        cli_dir = webcompy_pkg / "cli"
        cli_dir.mkdir()
        (cli_dir / "__init__.py").write_text("")
        (cli_dir / "_server.py").write_text("# server")
        app_dir = webcompy_pkg / "app"
        app_dir.mkdir()
        (app_dir / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()

        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
        )
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            assert "webcompy/__init__.py" in names
            assert "webcompy/app/__init__.py" in names
            assert "webcompy/cli/__init__.py" in names
            assert "webcompy/cli/_server.py" in names

    def test_content_hash_filename(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()

        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
        )
        assert re.match(r"myapp-0\+sha\.[0-9a-f]{8}-py3-none-any\.whl", result.name)

    def test_top_level_includes_cli(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        cli_dir = webcompy_pkg / "cli"
        cli_dir.mkdir()
        (cli_dir / "__init__.py").write_text("")
        app_dir = webcompy_pkg / "app"
        app_dir.mkdir()
        (app_dir / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()

        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
        )
        with zipfile.ZipFile(result) as zf:
            dist_info = next(n for n in zf.namelist() if n.endswith("/top_level.txt"))
            top_level = zf.read(dist_info).decode()
            lines = top_level.strip().split("\n")
            assert "webcompy" in lines
            assert "myapp" in lines


class TestMakeWebcompyAppPackageBundledDeps:
    def test_bundled_deps_included(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        click_pkg = tmp_path / "click"
        click_pkg.mkdir()
        (click_pkg / "__init__.py").write_text("# click")
        (click_pkg / "core.py").write_text("# core")
        dest = tmp_path / "dist"
        dest.mkdir()

        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
            bundled_deps=[("click", click_pkg)],
        )
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            assert "click/__init__.py" in names
            assert "click/core.py" in names

    def test_bundled_deps_in_top_level(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        click_pkg = tmp_path / "click"
        click_pkg.mkdir()
        (click_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()

        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
            bundled_deps=[("click", click_pkg)],
        )
        with zipfile.ZipFile(result) as zf:
            dist_info = next(n for n in zf.namelist() if n.endswith("/top_level.txt"))
            top_level = zf.read(dist_info).decode()
            lines = top_level.strip().split("\n")
            assert "webcompy" in lines
            assert "myapp" in lines
            assert "click" in lines

    def test_no_bundled_deps(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()

        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
        )
        with zipfile.ZipFile(result) as zf:
            dist_info = next(n for n in zf.namelist() if n.endswith("/top_level.txt"))
            top_level = zf.read(dist_info).decode()
            lines = top_level.strip().split("\n")
            assert "webcompy" in lines
            assert "myapp" in lines

    def test_single_file_module_bundled_dep(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        six_dir = tmp_path / "six"
        six_dir.mkdir()
        (six_dir / "six.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()

        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
            bundled_deps=[("six", six_dir)],
        )
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            assert "six.py" in names
            dist_info = next(n for n in names if n.endswith("/top_level.txt"))
            top_level = zf.read(dist_info).decode()
            lines = top_level.strip().split("\n")
            assert "six" in lines


class TestMakeBrowserWebcompyWheel:
    def _create_package(self, tmp_path):
        webcompy = tmp_path / "webcompy"
        webcompy.mkdir()
        (webcompy / "__init__.py").write_text("")
        (webcompy / "app").mkdir()
        (webcompy / "app" / "__init__.py").write_text("")
        (webcompy / "elements").mkdir()
        (webcompy / "elements" / "__init__.py").write_text("")
        (webcompy / "cli").mkdir()
        (webcompy / "cli" / "__init__.py").write_text("")
        (webcompy / "cli" / "server.py").write_text("# server-only")
        return webcompy

    def test_contains_all_source_files(self, tmp_path):
        webcompy = self._create_package(tmp_path)
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_browser_webcompy_wheel(webcompy, dest, "0.0.1")
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            # All source files are included (no Browser-only exclude logic)
            assert "webcompy/cli/__init__.py" in names
            assert "webcompy/cli/server.py" in names

    def test_contains_framework(self, tmp_path):
        webcompy = self._create_package(tmp_path)
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_browser_webcompy_wheel(webcompy, dest, "0.0.1")
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            assert "webcompy/__init__.py" in names
            assert "webcompy/app/__init__.py" in names
            assert "webcompy/elements/__init__.py" in names

    def test_has_content_hash_filename(self, tmp_path):
        webcompy = self._create_package(tmp_path)
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_browser_webcompy_wheel(webcompy, dest, "0.0.1")
        assert re.match(r"webcompy-0\+sha\.[0-9a-f]{8}-py3-none-any\.whl", result.name)

    def test_metadata_contains_hash_version(self, tmp_path):
        webcompy = self._create_package(tmp_path)
        dest = tmp_path / "dist"
        dest.mkdir()
        result = make_browser_webcompy_wheel(webcompy, dest, "2.3.4")
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            meta_path = next(n for n in names if n.endswith("/METADATA"))
            metadata = zf.read(meta_path).decode()
            assert "Version: 0+sha." in metadata


class TestMakeWebcompyAppPackageSkipWebcompy:
    def test_skip_webcompy_excludes_framework(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        (webcompy_pkg / "app").mkdir()
        (webcompy_pkg / "app" / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()

        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
            skip_webcompy=True,
        )
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            assert "myapp/__init__.py" in names
            webcompy_entries = [n for n in names if n.startswith("webcompy/")]
            assert len(webcompy_entries) == 0, f"webcompy found when skip_webcompy=True: {webcompy_entries}"

    def test_skip_webcompy_top_level_excludes_webcompy(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()

        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
            skip_webcompy=True,
        )
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            dist_info = next(n for n in names if n.endswith("/top_level.txt"))
            top_level = zf.read(dist_info).decode()
            lines = top_level.strip().split("\n")
            assert "myapp" in lines
            assert "webcompy" not in lines

    def test_skip_webcompy_with_bundled_deps(self, tmp_path):
        webcompy_pkg = tmp_path / "webcompy"
        webcompy_pkg.mkdir()
        (webcompy_pkg / "__init__.py").write_text("")
        app_pkg = tmp_path / "myapp"
        app_pkg.mkdir()
        (app_pkg / "__init__.py").write_text("")
        click_pkg = tmp_path / "click"
        click_pkg.mkdir()
        (click_pkg / "__init__.py").write_text("")
        dest = tmp_path / "dist"
        dest.mkdir()

        result = make_webcompy_app_package(
            dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
            skip_webcompy=True,
            bundled_deps=[("click", click_pkg)],
        )
        with zipfile.ZipFile(result) as zf:
            names = zf.namelist()
            assert "myapp/__init__.py" in names
            assert "click/__init__.py" in names
            webcompy_entries = [n for n in names if n.startswith("webcompy/")]
            assert len(webcompy_entries) == 0, f"webcompy found when skip_webcompy=True: {webcompy_entries}"
            dist_info = next(n for n in names if n.endswith("/top_level.txt"))
            top_level = zf.read(dist_info).decode()
            lines = top_level.strip().split("\n")
            assert "myapp" in lines
            assert "click" in lines
            assert "webcompy" not in lines


def _create_multi_file_package(root, name: str):
    pkg = root / name
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text(f"# {name}\n", encoding="utf-8")
    (pkg / "z_mod.py").write_text("Z = 1\n", encoding="utf-8")
    (pkg / "a_mod.py").write_text("A = 2\n", encoding="utf-8")
    (pkg / "py.typed").write_text("", encoding="utf-8")
    for sub_name in ("zeta", "alpha"):
        sub = pkg / sub_name
        sub.mkdir()
        (sub / "__init__.py").write_text("", encoding="utf-8")
        (sub / "sub_b.py").write_text(f"NAME = '{sub_name}_b'\n", encoding="utf-8")
        (sub / "sub_a.pyi").write_text("NAME: str\n", encoding="utf-8")
        (sub / "style.css").write_text(".box { color: red; }\n", encoding="utf-8")
    return pkg


class TestDeterministicWheelOutput:
    def test_os_walk_order_does_not_affect_wheel_bytes_or_order(self, tmp_path, monkeypatch):
        import os
        import random

        webcompy_pkg = _create_multi_file_package(tmp_path / "src", "webcompy")
        app_pkg = _create_multi_file_package(tmp_path / "src", "myapp")

        real_walk = os.walk

        def _build_all(mode: str, out_dir, seed: int = 0):
            rng = random.Random(seed)

            def fake_walk(top, *args, **kwargs):
                for root, dirs, files in real_walk(top, *args, **kwargs):
                    if mode == "reversed":
                        dirs.reverse()
                        files = list(reversed(files))
                    elif mode == "shuffled":
                        rng.shuffle(dirs)
                        files = list(files)
                        rng.shuffle(files)
                    yield root, dirs, files

            monkeypatch.setattr(os, "walk", fake_walk)
            out_dir.mkdir(parents=True, exist_ok=True)
            w1 = make_wheel("myapp", app_pkg, out_dir, "1.0.0")
            w2 = make_bundled_wheel(
                "bundle_app",
                [("webcompy", webcompy_pkg), ("myapp", app_pkg)],
                out_dir,
                "1.0.0",
                extra_files=[("z_extra.txt", b"z"), ("a_extra.txt", b"a")],
            )
            w3 = make_browser_webcompy_wheel(webcompy_pkg, out_dir / "fw", "0.0.0")
            w4 = make_webcompy_app_package(out_dir / "app", webcompy_pkg, app_pkg, "0.0.0")
            return [w1, w2, w3, w4]

        (tmp_path / "out_fwd" / "fw").mkdir(parents=True)
        (tmp_path / "out_fwd" / "app").mkdir(parents=True)
        (tmp_path / "out_rev" / "fw").mkdir(parents=True)
        (tmp_path / "out_rev" / "app").mkdir(parents=True)
        (tmp_path / "out_shuf" / "fw").mkdir(parents=True)
        (tmp_path / "out_shuf" / "app").mkdir(parents=True)

        fwd = _build_all("forward", tmp_path / "out_fwd")
        rev = _build_all("reversed", tmp_path / "out_rev")
        shuf = _build_all("shuffled", tmp_path / "out_shuf", seed=42)

        for a, b, c in zip(fwd, rev, shuf, strict=True):
            assert a.name == b.name == c.name
            assert a.read_bytes() == b.read_bytes() == c.read_bytes()
            with zipfile.ZipFile(a) as zf:
                names = zf.namelist()
                payload_names = [n for n in names if ".dist-info/" not in n]
                dist_names = [n for n in names if ".dist-info/" in n]
                assert payload_names == sorted(payload_names)
                assert names == payload_names + dist_names
                assert [n.rsplit("/", 1)[-1] for n in dist_names] == [
                    "METADATA",
                    "WHEEL",
                    "top_level.txt",
                    "RECORD",
                ]
                record_path = dist_names[-1]
                record_lines = zf.read(record_path).decode("utf-8").strip().splitlines()
                assert [line.split(",")[0] for line in record_lines] == names

    def test_bundled_deps_and_extra_files_order_invariance(self, tmp_path):
        webcompy_pkg = _create_multi_file_package(tmp_path / "w1", "webcompy")
        app_pkg = _create_multi_file_package(tmp_path / "w1", "myapp")
        dep_a = _create_multi_file_package(tmp_path / "deps", "dep_alpha")
        dep_b = _create_multi_file_package(tmp_path / "deps", "dep_beta")

        d1 = tmp_path / "d1"
        d2 = tmp_path / "d2"
        d1.mkdir()
        d2.mkdir()

        app1 = make_webcompy_app_package(
            d1,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
            bundled_deps=[("dep_alpha", dep_a), ("dep_beta", dep_b)],
        )
        app2 = make_webcompy_app_package(
            d2,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
            bundled_deps=[("dep_beta", dep_b), ("dep_alpha", dep_a)],
        )
        assert app1.name == app2.name
        assert app1.read_bytes() == app2.read_bytes()

        b1 = make_bundled_wheel(
            "combo",
            [("dep_alpha", dep_a), ("dep_beta", dep_b)],
            d1,
            "1.0.0",
            extra_files=[("z.txt", b"2"), ("a.txt", b"1")],
        )
        b2 = make_bundled_wheel(
            "combo",
            [("dep_beta", dep_b), ("dep_alpha", dep_a)],
            d2,
            "1.0.0",
            extra_files=[("a.txt", b"1"), ("z.txt", b"2")],
        )
        assert b1.read_bytes() == b2.read_bytes()

    def test_content_hash_invariant_to_unused_version_and_sensitive_to_changes(self, tmp_path):
        webcompy_pkg = _create_multi_file_package(tmp_path / "src", "webcompy")
        app_pkg = _create_multi_file_package(tmp_path / "src", "myapp")

        out1 = tmp_path / "out1"
        out2 = tmp_path / "out2"
        out3 = tmp_path / "out3"
        out1.mkdir()
        out2.mkdir()
        out3.mkdir()

        fw1 = make_browser_webcompy_wheel(webcompy_pkg, out1, "0.0.1")
        fw2 = make_browser_webcompy_wheel(webcompy_pkg, out2, "9.9.9")
        assert fw1.name == fw2.name
        assert fw1.read_bytes() == fw2.read_bytes()

        app1 = make_webcompy_app_package(out1, webcompy_pkg, app_pkg, "0.0.1", skip_webcompy=True)
        app2 = make_webcompy_app_package(out2, webcompy_pkg, app_pkg, "9.9.9", skip_webcompy=True)
        assert app1.name == app2.name
        assert app1.read_bytes() == app2.read_bytes()

        (app_pkg / "a_mod.py").write_text("A = 999\n", encoding="utf-8")
        app3 = make_webcompy_app_package(out3, webcompy_pkg, app_pkg, "0.0.1", skip_webcompy=True)
        assert app3.name != app1.name

    def test_zip_info_metadata_normalized(self, tmp_path):
        webcompy_pkg = _create_multi_file_package(tmp_path / "src", "webcompy")
        app_pkg = _create_multi_file_package(tmp_path / "src", "myapp")
        dest = tmp_path / "dist"
        dest.mkdir()

        whl = make_webcompy_app_package(dest, webcompy_pkg, app_pkg, "1.0.0")
        with zipfile.ZipFile(whl) as zf:
            for info in zf.infolist():
                assert info.date_time == (1980, 1, 1, 0, 0, 0)
                assert info.create_system == 3
                assert info.external_attr == (0o100644 << 16)
                assert info.compress_type == zipfile.ZIP_DEFLATED


class TestVirtualEnvPruning:
    def test_excludes_dot_venv_and_venv_from_discovery_collection_and_wheels(self, tmp_path):
        webcompy_pkg = _create_multi_file_package(tmp_path / "src", "webcompy")
        app_pkg = _create_multi_file_package(tmp_path / "src", "myapp")

        for venv_name in (".venv", "venv"):
            venv_dir = app_pkg / venv_name / "lib" / "site_pkg"
            venv_dir.mkdir(parents=True)
            (venv_dir / "__init__.py").write_text("", encoding="utf-8")
            (venv_dir / "leak.py").write_text("LEAK = True\n", encoding="utf-8")
            (venv_dir / "data.json").write_text('{"leak": true}', encoding="utf-8")

        packages = _discover_packages(app_pkg)
        assert all(".venv" not in p and "venv" not in p.split(".") for p in packages)

        collected = _collect_package_files(app_pkg, packages, {"myapp": ["**/*.json"]})
        assert all(".venv" not in arc and not arc.startswith("myapp/venv/") for _, arc in collected)

        dest = tmp_path / "dist"
        dest.mkdir()
        plain_whl = make_wheel("myapp", app_pkg, dest, "1.0.0", {"myapp": ["**/*.json"]})
        app_whl = make_webcompy_app_package(dest, webcompy_pkg, app_pkg, "1.0.0")

        for whl in (plain_whl, app_whl):
            with zipfile.ZipFile(whl) as zf:
                names = zf.namelist()
                assert not any(".venv" in n or "/venv/" in n for n in names)
                top_level_name = next(n for n in names if n.endswith("/top_level.txt"))
                top_levels = zf.read(top_level_name).decode("utf-8").splitlines()
                assert ".venv" not in top_levels
                assert "venv" not in top_levels
                record_name = next(n for n in names if n.endswith("/RECORD"))
                record_text = zf.read(record_name).decode("utf-8")
                assert ".venv" not in record_text
                assert "/venv/" not in record_text


class TestGetZipFilename:
    def test_normalization_and_extension(self):
        assert get_zip_filename("myapp", "0+sha.12345678") == "myapp-0+sha.12345678.zip"
        assert get_zip_filename("my-app.pkg", "0+sha.abcdef01") == "my_app_pkg-0+sha.abcdef01.zip"
        assert get_zip_filename("WebComPy", "0+sha.00000000") == "webcompy-0+sha.00000000.zip"


class TestZipArchiveBuilders:
    def test_make_browser_webcompy_zip_omits_dist_info_and_server_packages(self, tmp_path):
        src_root = tmp_path / "src"
        webcompy_pkg = _create_multi_file_package(src_root, "webcompy")
        # Sibling server-only packages under the same parent must never leak
        for sibling in ("webcompy_cli", "webcompy_server", "webcompy_testing"):
            _create_multi_file_package(src_root, sibling)
        # Nested virtualenvs inside the package tree must be pruned
        for venv_name in (".venv", "venv"):
            venv_dir = webcompy_pkg / venv_name / "site_pkg"
            venv_dir.mkdir(parents=True)
            (venv_dir / "__init__.py").write_text("", encoding="utf-8")
            (venv_dir / "leak.py").write_text("LEAK = True\n", encoding="utf-8")

        dest = tmp_path / "out"
        dest.mkdir()
        fw_zip = make_browser_webcompy_zip(webcompy_pkg, dest)

        assert re.fullmatch(r"webcompy-0\+sha\.[0-9a-f]{8}\.zip", fw_zip.name)
        with zipfile.ZipFile(fw_zip) as zf:
            names = zf.namelist()
            assert "webcompy/__init__.py" in names
            assert not any(".dist-info/" in n for n in names)
            assert not any(
                n.startswith(("webcompy_cli/", "webcompy_server/", "webcompy_testing/", ".venv/", "venv/"))
                or ".venv/" in n
                or "/venv/" in n
                for n in names
            )

    def test_make_webcompy_app_zip_split_and_bundled(self, tmp_path):
        src_root = tmp_path / "src"
        webcompy_pkg = _create_multi_file_package(src_root, "webcompy")
        app_pkg = _create_multi_file_package(src_root, "myapp")
        dep_pkg = _create_multi_file_package(tmp_path / "deps", "aiofiles")
        (app_pkg / "server_only").mkdir()
        (app_pkg / "server_only" / "__init__.py").write_text("", encoding="utf-8")
        for venv_name in (".venv", "venv"):
            venv_dir = app_pkg / venv_name / "pkg"
            venv_dir.mkdir(parents=True)
            (venv_dir / "__init__.py").write_text("", encoding="utf-8")

        split_dest = tmp_path / "split"
        split_dest.mkdir()
        split_zip = make_webcompy_app_zip(
            split_dest,
            webcompy_pkg,
            app_pkg,
            "1.0.0",
            bundled_deps=[("aiofiles", dep_pkg)],
            skip_webcompy=True,
            exclude_rel_prefixes=["server_only"],
        )
        assert re.fullmatch(r"myapp-0\+sha\.[0-9a-f]{8}\.zip", split_zip.name)
        with zipfile.ZipFile(split_zip) as zf:
            names = zf.namelist()
            assert "myapp/__init__.py" in names
            assert "aiofiles/__init__.py" in names
            assert not any(n.startswith("webcompy/") for n in names)
            assert not any(".dist-info/" in n for n in names)
            assert not any("server_only/" in n for n in names)
            assert not any(".venv" in n or "/venv/" in n for n in names)

        bundled_dest = tmp_path / "bundled"
        bundled_dest.mkdir()
        bundled_zip = make_webcompy_app_zip(
            bundled_dest,
            webcompy_pkg,
            app_pkg,
            "2.0.0",
            bundled_deps=[("aiofiles", dep_pkg)],
            skip_webcompy=False,
        )
        assert re.fullmatch(r"myapp-0\+sha\.[0-9a-f]{8}\.zip", bundled_zip.name)
        with zipfile.ZipFile(bundled_zip) as zf:
            names = zf.namelist()
            assert "webcompy/__init__.py" in names
            assert "myapp/__init__.py" in names
            assert "aiofiles/__init__.py" in names
            assert not any(".dist-info/" in n for n in names)

    def test_zip_determinism_version_and_dep_order_invariance_and_hash_sensitivity(self, tmp_path):
        webcompy_pkg = _create_multi_file_package(tmp_path / "src", "webcompy")
        app_pkg = _create_multi_file_package(tmp_path / "src", "myapp")
        dep_a = _create_multi_file_package(tmp_path / "deps", "dep_alpha")
        dep_b = _create_multi_file_package(tmp_path / "deps", "dep_beta")

        d1 = tmp_path / "d1"
        d2 = tmp_path / "d2"
        d3 = tmp_path / "d3"
        d1.mkdir()
        d2.mkdir()
        d3.mkdir()

        fw1 = make_browser_webcompy_zip(webcompy_pkg, d1, "0.0.1")
        fw2 = make_browser_webcompy_zip(webcompy_pkg, d2, "9.9.9")
        assert fw1.name == fw2.name
        assert fw1.read_bytes() == fw2.read_bytes()

        app1 = make_webcompy_app_zip(
            d1,
            webcompy_pkg,
            app_pkg,
            "0.0.1",
            bundled_deps=[("dep_alpha", dep_a), ("dep_beta", dep_b)],
        )
        app2 = make_webcompy_app_zip(
            d2,
            webcompy_pkg,
            app_pkg,
            "9.9.9",
            bundled_deps=[("dep_beta", dep_b), ("dep_alpha", dep_a)],
        )
        assert app1.name == app2.name
        assert app1.read_bytes() == app2.read_bytes()

        (app_pkg / "a_mod.py").write_text("A = 42\n", encoding="utf-8")
        app3 = make_webcompy_app_zip(
            d3,
            webcompy_pkg,
            app_pkg,
            "0.0.1",
            bundled_deps=[("dep_alpha", dep_a), ("dep_beta", dep_b)],
        )
        assert app3.name != app1.name

    def test_zip_info_metadata_normalized(self, tmp_path):
        webcompy_pkg = _create_multi_file_package(tmp_path / "src", "webcompy")
        app_pkg = _create_multi_file_package(tmp_path / "src", "myapp")
        dest = tmp_path / "dist"
        dest.mkdir()

        app_zip = make_webcompy_app_zip(dest, webcompy_pkg, app_pkg)
        with zipfile.ZipFile(app_zip) as zf:
            for info in zf.infolist():
                assert info.date_time == (1980, 1, 1, 0, 0, 0)
                assert info.compress_type == zipfile.ZIP_DEFLATED
                assert info.create_system == 3
                assert info.external_attr == (0o100644 << 16)


class TestMakeWorkerDepsZip:
    def test_empty_bundled_deps_returns_none(self, tmp_path):
        dest = tmp_path / "dist"
        dest.mkdir()
        assert make_worker_deps_zip(dest, "chart", []) is None

    def test_deterministic_hash_and_normalized_metadata(self, tmp_path):
        pkg_a = _create_multi_file_package(tmp_path / "src", "pkg_a")
        dest1 = tmp_path / "dist1"
        dest2 = tmp_path / "dist2"
        dest1.mkdir()
        dest2.mkdir()

        zip1 = make_worker_deps_zip(dest1, "chart-worker", [("pkg_a", pkg_a)])
        zip2 = make_worker_deps_zip(dest2, "chart-worker", [("pkg_a", pkg_a)])
        assert zip1 is not None and zip2 is not None
        assert zip1.name == zip2.name
        assert zip1.name.startswith("worker_chart_worker_deps-0+sha.")
        assert zip1.name.endswith(".zip")
        assert zip1.read_bytes() == zip2.read_bytes()

        with zipfile.ZipFile(zip1) as zf:
            names = set(zf.namelist())
            assert "pkg_a/__init__.py" in names
            assert "pkg_a/a_mod.py" in names
            assert all(not n.startswith("webcompy/") for n in names)
            for info in zf.infolist():
                assert info.date_time == (1980, 1, 1, 0, 0, 0)
                assert info.compress_type == zipfile.ZIP_DEFLATED
                assert info.create_system == 3
                assert info.external_attr == (0o100644 << 16)

    def test_single_module_with_mismatched_parent_dir(self, tmp_path):
        parent_dir = tmp_path / "shared_site_dir"
        parent_dir.mkdir()
        (parent_dir / "solo_mod.py").write_text("VALUE = 42\n", encoding="utf-8")
        dest = tmp_path / "dist"
        dest.mkdir()

        zip_path = make_worker_deps_zip(dest, "solo", [("solo_mod", parent_dir)])
        assert zip_path is not None
        with zipfile.ZipFile(zip_path) as zf:
            assert zf.namelist() == ["solo_mod.py"]

    def test_single_module_in_shared_site_dir_excludes_siblings(self, tmp_path):
        parent_dir = tmp_path / "shared_site_dir"
        parent_dir.mkdir()
        (parent_dir / "solo_mod.py").write_text("VALUE = 42\n", encoding="utf-8")
        (parent_dir / "unrelated.py").write_text("OTHER = 1\n", encoding="utf-8")
        sibling_pkg = parent_dir / "shared_dep"
        sibling_pkg.mkdir()
        (sibling_pkg / "__init__.py").write_text("SHARED = True\n", encoding="utf-8")

        dest_dir_arg = tmp_path / "dist_dir_arg"
        dest_dir_arg.mkdir()
        zip_from_dir = make_worker_deps_zip(dest_dir_arg, "solo", [("solo_mod", parent_dir)])
        assert zip_from_dir is not None
        with zipfile.ZipFile(zip_from_dir) as zf:
            assert zf.namelist() == ["solo_mod.py"]

        dest_file_arg = tmp_path / "dist_file_arg"
        dest_file_arg.mkdir()
        zip_from_file = make_worker_deps_zip(dest_file_arg, "solo", [("solo_mod", parent_dir / "solo_mod.py")])
        assert zip_from_file is not None
        with zipfile.ZipFile(zip_from_file) as zf:
            assert zf.namelist() == ["solo_mod.py"]
        assert zip_from_dir.name == zip_from_file.name
        assert zip_from_dir.read_bytes() == zip_from_file.read_bytes()


class TestWorkerWebcompyZipPruning:
    def test_make_browser_webcompy_zip_exclude_rel_prefixes(self, tmp_path):
        webcompy_pkg = _create_multi_file_package(tmp_path / "src", "webcompy")
        (webcompy_pkg / "data").mkdir()
        (webcompy_pkg / "data" / "__init__.py").write_text("", encoding="utf-8")
        (webcompy_pkg / "ui").mkdir()
        (webcompy_pkg / "ui" / "__init__.py").write_text("", encoding="utf-8")
        (webcompy_pkg / "ui" / "button.py").write_text("X = 1\n", encoding="utf-8")

        dest = tmp_path / "out"
        dest.mkdir()
        pruned = make_browser_webcompy_zip(webcompy_pkg, dest, exclude_rel_prefixes=("ui",))
        with zipfile.ZipFile(pruned) as zf:
            names = set(zf.namelist())
            assert "webcompy/__init__.py" in names
            assert "webcompy/data/__init__.py" in names
            assert not any(n.startswith("webcompy/ui/") for n in names)

    def test_make_worker_webcompy_zip_prunes_or_keeps_ui(self, tmp_path):
        from webcompy_cli._wheel_builder import make_worker_webcompy_zip

        webcompy_pkg = _create_multi_file_package(tmp_path / "src", "webcompy")
        (webcompy_pkg / "data").mkdir()
        (webcompy_pkg / "data" / "__init__.py").write_text("", encoding="utf-8")
        (webcompy_pkg / "ui").mkdir()
        (webcompy_pkg / "ui" / "__init__.py").write_text("", encoding="utf-8")
        (webcompy_pkg / "ui" / "table.py").write_text("Y = 2\n", encoding="utf-8")

        d_pruned = tmp_path / "pruned"
        d_pruned2 = tmp_path / "pruned2"
        d_full = tmp_path / "full"
        d_pruned.mkdir()
        d_pruned2.mkdir()
        d_full.mkdir()

        pruned_zip = make_worker_webcompy_zip(webcompy_pkg, d_pruned, include_ui=False)
        pruned_zip2 = make_worker_webcompy_zip(webcompy_pkg, d_pruned2, include_ui=False)
        assert re.fullmatch(r"webcompy_worker-0\+sha\.[0-9a-f]{8}\.zip", pruned_zip.name)
        assert pruned_zip.name == pruned_zip2.name
        assert pruned_zip.read_bytes() == pruned_zip2.read_bytes()
        with zipfile.ZipFile(pruned_zip) as zf:
            names = set(zf.namelist())
            assert "webcompy/__init__.py" in names
            assert "webcompy/data/__init__.py" in names
            assert not any(n.startswith("webcompy/ui/") for n in names)

        full_zip = make_worker_webcompy_zip(webcompy_pkg, d_full, include_ui=True)
        assert re.fullmatch(r"webcompy-0\+sha\.[0-9a-f]{8}\.zip", full_zip.name)
        with zipfile.ZipFile(full_zip) as zf:
            names = set(zf.namelist())
            assert "webcompy/data/__init__.py" in names
            assert "webcompy/ui/__init__.py" in names
            assert "webcompy/ui/table.py" in names

    def test_make_worker_deps_zip_can_exclude_webcompy_ui(self, tmp_path):
        webcompy_pkg = _create_multi_file_package(tmp_path / "src", "webcompy")
        (webcompy_pkg / "data").mkdir()
        (webcompy_pkg / "data" / "__init__.py").write_text("", encoding="utf-8")
        (webcompy_pkg / "ui").mkdir()
        (webcompy_pkg / "ui" / "__init__.py").write_text("", encoding="utf-8")
        helper_pkg = _create_multi_file_package(tmp_path / "src", "helper")
        (helper_pkg / "ui").mkdir()
        (helper_pkg / "ui" / "__init__.py").write_text("", encoding="utf-8")

        dest = tmp_path / "out"
        dest.mkdir()
        w_zip = make_worker_deps_zip(
            dest,
            "data_worker",
            [("webcompy", webcompy_pkg), ("helper", helper_pkg)],
            exclude_webcompy_ui=True,
        )
        assert w_zip is not None
        with zipfile.ZipFile(w_zip) as zf:
            names = set(zf.namelist())
            assert "webcompy/data/__init__.py" in names
            assert not any(n.startswith("webcompy/ui/") for n in names)
            assert "helper/ui/__init__.py" in names
