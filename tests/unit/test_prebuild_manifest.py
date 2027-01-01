from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from dataclasses import FrozenInstanceError
from pathlib import Path
from types import MappingProxyType
from typing import Any, cast

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.elements import raw as html
from webcompy.exception import WebComPyException
from webcompy.ui._styles import load_ui_styles_manifest
from webcompy_server import (
    PREBUILD_MANIFEST_FILENAME,
    PREBUILD_SCHEMA_VERSION,
    PrebuildManifest,
    PrebuildStaticRouteMeta,
    load_prebuild_manifest,
)
from webcompy_server._html import PYODIDE_VERSION
from webcompy_server._prebuild import validate_prebuild_manifest


@define_component()
def SampleApp(_ctx):
    return html.DIV({}, "sample")


_SAMPLE_UI_CSS_FILES: dict[str, str] = dict(load_ui_styles_manifest())
_SAMPLE_STATIC_CSS_FILES: dict[str, str] = {"site.css": "_webcompy-static/site.1234abcd.css"}


def _write_hashed_css_files(
    public_dir: Path,
    ui_css_files: Mapping[str, str] | None = None,
    static_css_files: Mapping[str, str] | None = None,
) -> None:
    ui_files = _SAMPLE_UI_CSS_FILES if ui_css_files is None else ui_css_files
    for hashed_name in ui_files.values():
        target = public_dir / "_webcompy-ui" / hashed_name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"body{color:black;}")
    static_files = _SAMPLE_STATIC_CSS_FILES if static_css_files is None else static_css_files
    for hashed_rel in static_files.values():
        target = public_dir / hashed_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"body{margin:0;}")


def _sample_manifest_dict(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "schema_version": PREBUILD_SCHEMA_VERSION,
        "webcompy_version": "0.0.13",
        "pyodide_version": PYODIDE_VERSION,
        "app_package_name": "my_app",
        "app_version": "0.0.0",
        "base_url": "/",
        "wheel_mode": "bundled",
        "wheel_filename": "my_app-0+sha.12345678-py3-none-any.whl",
        "fw_wheel_filename": "",
        "extra_wheel_filenames": None,
        "pyodide_package_names": ["numpy"],
        "wasm_serving": "cdn",
        "wasm_asset_files": {},
        "runtime_serving": "cdn",
        "runtime_asset_files": [],
        "lockfile_url": None,
        "resource_allow_list": ["templates/card.html"],
        "resource_version": "9f8e7d6c",
        "static_files": ["favicon.ico"],
        "static_routes": [
            {
                "path": "llms.txt",
                "media_type": "text/plain; charset=utf-8",
                "cache_control": "public, max-age=0, must-revalidate",
            }
        ],
        "ui_css_files": dict(_SAMPLE_UI_CSS_FILES),
        "static_css_files": dict(_SAMPLE_STATIC_CSS_FILES),
        "pwa_enabled": False,
        "loading_template_html": None,
        "prerender_mode": "static",
        "prerendered_routes": {"": "index.html", "about": "about/index.html"},
        "has_404_html": True,
        "ssr_enabled": True,
    }
    data.update(overrides)
    return data


def test_prebuild_manifest_roundtrip_and_immutability(tmp_path: Path):
    data = _sample_manifest_dict()
    manifest = PrebuildManifest.from_dict(data, prebuilt_dir=tmp_path, embedded_resources={"a.txt": b"hi"})

    assert manifest.schema_version == 3
    assert dict(manifest.ui_css_files) == _SAMPLE_UI_CSS_FILES
    assert dict(manifest.static_css_files) == _SAMPLE_STATIC_CSS_FILES
    assert manifest.static_routes == (
        PrebuildStaticRouteMeta(
            path="llms.txt",
            media_type="text/plain; charset=utf-8",
            cache_control="public, max-age=0, must-revalidate",
        ),
    )
    assert manifest.prebuilt_dir == tmp_path
    assert manifest.embedded_resources == {"a.txt": b"hi"}

    serialized = manifest.to_dict()
    assert serialized == data
    assert "prebuilt_dir" not in serialized
    assert "embedded_resources" not in serialized

    with pytest.raises(FrozenInstanceError):
        cast("Any", manifest).wheel_filename = "other.whl"
    with pytest.raises(TypeError):
        cast("Any", manifest.prerendered_routes)["new"] = "new/index.html"


def test_load_prebuild_manifest_errors(tmp_path: Path):
    with pytest.raises(WebComPyException, match="Prebuild manifest not found"):
        load_prebuild_manifest(tmp_path)

    manifest_file = tmp_path / PREBUILD_MANIFEST_FILENAME
    manifest_file.write_text("{not json", encoding="utf-8")
    with pytest.raises(WebComPyException, match="Invalid JSON"):
        load_prebuild_manifest(tmp_path)

    manifest_file.write_text(json.dumps(_sample_manifest_dict(schema_version=99)), encoding="utf-8")
    with pytest.raises(WebComPyException, match="Unsupported prebuild manifest schema_version=99"):
        load_prebuild_manifest(tmp_path)


def test_validate_prebuild_manifest_o1_checks(tmp_path: Path, caplog: pytest.LogCaptureFixture):
    manifest_file = tmp_path / PREBUILD_MANIFEST_FILENAME
    manifest_file.write_text(json.dumps(_sample_manifest_dict()), encoding="utf-8")
    manifest = load_prebuild_manifest(tmp_path)

    app = WebComPyApp(root_component=SampleApp, config=WebComPyAppConfig())

    with pytest.raises(WebComPyException, match="Prebuild public directory not found"):
        validate_prebuild_manifest(manifest, app, serve_assets=True)

    pkg_dir = tmp_path / "public" / "_webcompy-app-package"
    pkg_dir.mkdir(parents=True)
    with pytest.raises(WebComPyException, match="Prebuilt application wheel not found"):
        validate_prebuild_manifest(manifest, app, serve_assets=True)

    (pkg_dir / manifest.wheel_filename).write_bytes(b"wheel")
    with pytest.raises(WebComPyException, match="Prebuilt UI CSS bundle not found"):
        validate_prebuild_manifest(manifest, app, serve_assets=True)

    _write_hashed_css_files(tmp_path / "public", ui_css_files=manifest.ui_css_files, static_css_files={})
    with pytest.raises(WebComPyException, match="Prebuilt static CSS file not found"):
        validate_prebuild_manifest(manifest, app, serve_assets=True)

    _write_hashed_css_files(tmp_path / "public")
    validate_prebuild_manifest(manifest, app, serve_assets=True)

    bad_pyodide = PrebuildManifest.from_dict(_sample_manifest_dict(pyodide_version="999.0.0"), prebuilt_dir=tmp_path)
    with pytest.raises(WebComPyException, match="pyodide_version"):
        validate_prebuild_manifest(bad_pyodide, app, serve_assets=False)

    bad_base = PrebuildManifest.from_dict(_sample_manifest_dict(base_url="/sub/"), prebuilt_dir=tmp_path)
    with pytest.raises(WebComPyException, match="base_url"):
        validate_prebuild_manifest(bad_base, app, serve_assets=False)

    old_fw = PrebuildManifest.from_dict(_sample_manifest_dict(webcompy_version="0.0.1"), prebuilt_dir=tmp_path)
    with caplog.at_level(logging.WARNING):
        validate_prebuild_manifest(old_fw, app, serve_assets=False)
    assert any("webcompy 0.0.1" in r.message for r in caplog.records)

    no_dir = PrebuildManifest.from_dict(_sample_manifest_dict(), prebuilt_dir=None)
    with pytest.raises(WebComPyException, match="without a prebuilt_dir"):
        validate_prebuild_manifest(no_dir, app, serve_assets=True)
    validate_prebuild_manifest(no_dir, app, serve_assets=False)


def test_webcompy_server_top_level_exports() -> None:
    import webcompy_server

    assert "ServerResourcePort" in webcompy_server.__all__
    assert "InMemoryServerResourcePort" in webcompy_server.__all__
    assert not hasattr(webcompy_server, "ResourcePort")


def test_validate_prebuild_manifest_accepts_zip_archives(tmp_path: Path):
    pkg_dir = tmp_path / "public" / "_webcompy-app-package"
    pkg_dir.mkdir(parents=True)
    app_zip = "my_app-0+sha.12345678.zip"
    fw_zip = "webcompy-0+sha.abcdef01.zip"

    manifest = PrebuildManifest.from_dict(
        _sample_manifest_dict(
            wheel_mode="split",
            wheel_filename=app_zip,
            fw_wheel_filename=fw_zip,
            extra_wheel_filenames=[fw_zip],
            pyodide_package_names=[],
        ),
        prebuilt_dir=tmp_path,
    )
    app = WebComPyApp(root_component=SampleApp, config=WebComPyAppConfig())

    with pytest.raises(WebComPyException, match="Prebuilt application wheel not found"):
        validate_prebuild_manifest(manifest, app, serve_assets=True)

    (pkg_dir / app_zip).write_bytes(b"zip")
    with pytest.raises(WebComPyException, match="Prebuilt extra wheel not found"):
        validate_prebuild_manifest(manifest, app, serve_assets=True)

    (pkg_dir / fw_zip).write_bytes(b"fw")
    _write_hashed_css_files(tmp_path / "public")
    validate_prebuild_manifest(manifest, app, serve_assets=True)


def test_prebuild_manifest_worker_scripts_roundtrip_and_backward_compat(tmp_path: Path) -> None:
    legacy_dict = _sample_manifest_dict()
    assert "worker_scripts" not in legacy_dict
    legacy_manifest = PrebuildManifest.from_dict(legacy_dict)
    assert dict(legacy_manifest.worker_scripts) == {}
    assert "worker_scripts" not in legacy_manifest.to_dict()
    assert legacy_manifest.to_dict() == legacy_dict

    with_workers_dict = _sample_manifest_dict(worker_scripts={"math": "math-1234abcd.py"})
    worker_manifest = PrebuildManifest.from_dict(with_workers_dict, prebuilt_dir=tmp_path)
    assert dict(worker_manifest.worker_scripts) == {"math": "math-1234abcd.py"}
    assert worker_manifest.to_dict()["worker_scripts"] == {"math": "math-1234abcd.py"}
    with pytest.raises(TypeError):
        cast("Any", worker_manifest.worker_scripts)["x"] = "x.py"

    pkg_dir = tmp_path / "public" / "_webcompy-app-package"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / worker_manifest.wheel_filename).write_bytes(b"whl")
    app = WebComPyApp(root_component=SampleApp, config=WebComPyAppConfig())

    with pytest.raises(WebComPyException, match="Prebuilt worker script not found"):
        validate_prebuild_manifest(worker_manifest, app, serve_assets=True)

    worker_file = tmp_path / "public" / "_webcompy-worker" / "math-1234abcd.py"
    worker_file.parent.mkdir(parents=True)
    worker_file.write_text("run_worker(worker)\n", encoding="utf-8")
    _write_hashed_css_files(tmp_path / "public")
    validate_prebuild_manifest(worker_manifest, app, serve_assets=True)


@pytest.mark.parametrize(
    "bad_worker_scripts",
    [
        "not-a-dict",
        ["math.py"],
        {"": "math-1234.py"},
        {"math": "../escape.py"},
        {"math": "sub/dir.py"},
        {"math": "a\\b.py"},
        {"math": ".hidden.py"},
        {"math": "not_python.js"},
    ],
)
def test_prebuild_manifest_rejects_invalid_worker_scripts(bad_worker_scripts: object) -> None:
    with pytest.raises(WebComPyException, match="worker"):
        PrebuildManifest.from_dict(_sample_manifest_dict(worker_scripts=bad_worker_scripts))


def test_prebuild_manifest_worker_packages_and_archives_roundtrip(tmp_path: Path) -> None:
    legacy_dict = _sample_manifest_dict()
    assert "worker_packages" not in legacy_dict
    assert "worker_dep_archives" not in legacy_dict
    legacy_manifest = PrebuildManifest.from_dict(legacy_dict)
    assert dict(legacy_manifest.worker_packages) == {}
    assert dict(legacy_manifest.worker_dep_archives) == {}
    assert legacy_manifest.to_dict() == legacy_dict

    payload = _sample_manifest_dict(
        worker_packages={"chart": ["numpy", "scipy"]},
        worker_dep_archives={"chart": "worker_chart_deps-0+sha.1234abcd.zip"},
    )
    manifest = PrebuildManifest.from_dict(payload, prebuilt_dir=tmp_path)
    assert dict(manifest.worker_packages) == {"chart": ("numpy", "scipy")}
    assert dict(manifest.worker_dep_archives) == {"chart": "worker_chart_deps-0+sha.1234abcd.zip"}
    assert manifest.to_dict()["worker_packages"] == {"chart": ["numpy", "scipy"]}
    assert manifest.to_dict()["worker_dep_archives"] == {"chart": "worker_chart_deps-0+sha.1234abcd.zip"}
    with pytest.raises(TypeError):
        cast("Any", manifest.worker_packages)["x"] = ("y",)

    pkg_dir = tmp_path / "public" / "_webcompy-app-package"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / manifest.wheel_filename).write_bytes(b"whl")
    app = WebComPyApp(root_component=SampleApp, config=WebComPyAppConfig())

    with pytest.raises(WebComPyException, match="Prebuilt worker dependency archive not found"):
        validate_prebuild_manifest(manifest, app, serve_assets=True)

    (pkg_dir / "worker_chart_deps-0+sha.1234abcd.zip").write_bytes(b"zip")
    _write_hashed_css_files(tmp_path / "public")
    validate_prebuild_manifest(manifest, app, serve_assets=True)


@pytest.mark.parametrize(
    "bad_archives",
    [
        "not-a-dict",
        {"": "worker_chart_deps-0+sha.1234abcd.zip"},
        {"chart": "../escape.zip"},
        {"chart": "sub/dir.zip"},
        {"chart": "a\\b.zip"},
        {"chart": ".hidden.zip"},
        {"chart": "bad_space name.zip"},
        {"chart": "not_a_zip.whl"},
    ],
)
def test_prebuild_manifest_rejects_invalid_worker_dep_archives(bad_archives: object) -> None:
    with pytest.raises(WebComPyException, match="worker"):
        PrebuildManifest.from_dict(_sample_manifest_dict(worker_dep_archives=bad_archives))


def test_prebuild_manifest_worker_fw_archives_roundtrip_and_missing_check(tmp_path: Path) -> None:
    legacy_dict = _sample_manifest_dict()
    assert "worker_fw_archives" not in legacy_dict
    legacy_manifest = PrebuildManifest.from_dict(legacy_dict)
    assert dict(legacy_manifest.worker_fw_archives) == {}
    assert "worker_fw_archives" not in legacy_manifest.to_dict()

    payload = _sample_manifest_dict(
        worker_fw_archives={"db": "webcompy_worker-0+sha.1234abcd.zip"},
    )
    manifest = PrebuildManifest.from_dict(payload, prebuilt_dir=tmp_path)
    assert dict(manifest.worker_fw_archives) == {"db": "webcompy_worker-0+sha.1234abcd.zip"}
    assert manifest.to_dict()["worker_fw_archives"] == {"db": "webcompy_worker-0+sha.1234abcd.zip"}
    with pytest.raises(TypeError):
        cast("Any", manifest.worker_fw_archives)["x"] = "y.zip"

    pkg_dir = tmp_path / "public" / "_webcompy-app-package"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / manifest.wheel_filename).write_bytes(b"whl")
    app = WebComPyApp(root_component=SampleApp, config=WebComPyAppConfig())

    with pytest.raises(WebComPyException, match="Prebuilt worker framework archive not found"):
        validate_prebuild_manifest(manifest, app, serve_assets=True)

    (pkg_dir / "webcompy_worker-0+sha.1234abcd.zip").write_bytes(b"zip")
    _write_hashed_css_files(tmp_path / "public")
    validate_prebuild_manifest(manifest, app, serve_assets=True)


@pytest.mark.parametrize(
    "bad_archives",
    [
        "not-a-dict",
        {"": "webcompy_worker-0+sha.1234abcd.zip"},
        {"db": "../escape.zip"},
        {"db": "sub/dir.zip"},
        {"db": "a\\b.zip"},
        {"db": ".hidden.zip"},
        {"db": "bad_space name.zip"},
        {"db": "not_a_zip.whl"},
    ],
)
def test_prebuild_manifest_rejects_invalid_worker_fw_archives(bad_archives: object) -> None:
    with pytest.raises(WebComPyException, match="worker"):
        PrebuildManifest.from_dict(_sample_manifest_dict(worker_fw_archives=bad_archives))


@pytest.mark.parametrize(
    "bad_packages",
    [
        "not-a-dict",
        {"": ["numpy"]},
        {"chart": "numpy"},
        {"chart": [""]},
    ],
)
def test_prebuild_manifest_rejects_invalid_worker_packages(bad_packages: object) -> None:
    with pytest.raises(WebComPyException, match="worker"):
        PrebuildManifest.from_dict(_sample_manifest_dict(worker_packages=bad_packages))


@pytest.mark.parametrize(
    "bad_runtime_mode",
    ["micropython-worker", "other", "", 123, True],
)
def test_prebuild_manifest_rejects_unsupported_runtime_mode(bad_runtime_mode: object) -> None:
    with pytest.raises(WebComPyException, match="runtime_mode"):
        PrebuildManifest.from_dict(_sample_manifest_dict(runtime_mode=bad_runtime_mode))


@pytest.mark.parametrize(
    ("field_name", "field_value"),
    [
        ("mpy_wheel_filename", "webcompy_mpy-0+sha.1234abcd.zip"),
        ("app_worker_script", "_wc_app_worker-1234abcd.py"),
        ("mpy_wheel_filename", 123),
        ("app_worker_script", ["_wc_app_worker-1234abcd.py"]),
    ],
)
def test_prebuild_manifest_rejects_non_empty_retired_hybrid_fields(field_name: str, field_value: object) -> None:
    with pytest.raises(WebComPyException, match=field_name):
        PrebuildManifest.from_dict(_sample_manifest_dict(**{field_name: field_value}))
    with pytest.raises(WebComPyException, match=field_name):
        PrebuildManifest.from_dict(_sample_manifest_dict(runtime_mode="pyodide", **{field_name: field_value}))


@pytest.mark.parametrize(
    "legacy_fields",
    [
        {},
        {"runtime_mode": "pyodide"},
        {"runtime_mode": "pyodide", "mpy_wheel_filename": "", "app_worker_script": ""},
        {"mpy_wheel_filename": "", "app_worker_script": ""},
    ],
)
def test_prebuild_manifest_accepts_pyodide_and_omitted_runtime_mode(legacy_fields: dict[str, object]) -> None:
    manifest = PrebuildManifest.from_dict(_sample_manifest_dict(**legacy_fields))
    assert manifest.schema_version == 3
    assert dict(manifest.ui_css_files) == _SAMPLE_UI_CSS_FILES
    assert dict(manifest.static_css_files) == _SAMPLE_STATIC_CSS_FILES


def test_prebuild_manifest_js_runtime_files_default_roundtrip_and_validation(tmp_path: Path) -> None:
    base = PrebuildManifest.from_dict(_sample_manifest_dict())
    assert base.schema_version == 3
    assert isinstance(base.js_runtime_files, MappingProxyType)
    assert dict(base.js_runtime_files) == {}
    assert "js_runtime_files" not in base.to_dict()

    mapping = {
        "main.js": "main.1234abcd.js",
        "pre-paint.js": "pre-paint.5678ef90.js",
    }
    manifest = PrebuildManifest.from_dict(
        _sample_manifest_dict(js_runtime_files=mapping),
        prebuilt_dir=tmp_path,
    )
    assert dict(manifest.js_runtime_files) == mapping
    assert isinstance(manifest.js_runtime_files, MappingProxyType)
    assert manifest.to_dict()["js_runtime_files"] == mapping
    with pytest.raises(TypeError):
        cast("Any", manifest.js_runtime_files)["x.js"] = "x.11111111.js"

    pkg_dir = tmp_path / "public" / "_webcompy-app-package"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / manifest.wheel_filename).write_bytes(b"whl")
    app = WebComPyApp(root_component=SampleApp, config=WebComPyAppConfig())

    with pytest.raises(WebComPyException, match="Prebuilt JS runtime bundle not found"):
        validate_prebuild_manifest(manifest, app, serve_assets=True)

    rt_dir = tmp_path / "public" / "_webcompy-runtime"
    rt_dir.mkdir(parents=True)
    for hashed in mapping.values():
        (rt_dir / hashed).write_bytes(b"console.log(1);")
    _write_hashed_css_files(tmp_path / "public")
    validate_prebuild_manifest(manifest, app, serve_assets=True)


@pytest.mark.parametrize(
    "bad_js_runtime",
    [
        "not-a-dict",
        {"main.js": "../escape.js"},
        {"main.js": "sub/main.js"},
        {"../bad.js": "main.1234abcd.js"},
        {"main.js": "main.css"},
        {"": "main.1234abcd.js"},
    ],
)
def test_prebuild_manifest_rejects_invalid_js_runtime_files(bad_js_runtime: object) -> None:
    with pytest.raises(WebComPyException, match=r"JS runtime|js_runtime_files"):
        PrebuildManifest.from_dict(_sample_manifest_dict(js_runtime_files=bad_js_runtime))


def test_prebuild_manifest_rejects_schema_v2_with_migration_hint(tmp_path: Path) -> None:
    legacy_data = _sample_manifest_dict(schema_version=2)
    expected = r"Unsupported prebuild manifest schema_version=2; expected 3\. Rebuild prebuild artifacts\."
    with pytest.raises(WebComPyException, match=expected):
        PrebuildManifest.from_dict(legacy_data)

    manifest_file = tmp_path / PREBUILD_MANIFEST_FILENAME
    manifest_file.write_text(json.dumps(legacy_data), encoding="utf-8")
    with pytest.raises(WebComPyException, match=expected):
        load_prebuild_manifest(tmp_path)


@pytest.mark.parametrize(
    "bad_ui_css_files",
    [
        "not-a-dict",
        {"index.css": "_webcompy-ui/index.css"},
        {"index.css": "ui/index.1234abcd.css"},
        {"_webcompy-ui/index.css": "index.1234abcd.css"},
        {"index.css": "../index.1234abcd.css"},
        {"index.css": "index.txt"},
        {"": "index.1234abcd.css"},
    ],
)
def test_prebuild_manifest_rejects_unhashed_ui_css_files(bad_ui_css_files: object) -> None:
    with pytest.raises(WebComPyException, match=r"UI CSS|ui_css_files"):
        PrebuildManifest.from_dict(_sample_manifest_dict(ui_css_files=bad_ui_css_files))


@pytest.mark.parametrize(
    "bad_static_css_files",
    [
        "not-a-dict",
        {"site.css": "site.css"},
        {"site.css": "site.1234abcd.css"},
        {"site.css": "_webcompy-static/../site.css"},
        {"site.css": "/_webcompy-static/site.1234abcd.css"},
        {"/site.css": "_webcompy-static/site.1234abcd.css"},
        {"../site.css": "_webcompy-static/site.1234abcd.css"},
        {"": "_webcompy-static/site.1234abcd.css"},
    ],
)
def test_prebuild_manifest_rejects_unhashed_static_css_files(bad_static_css_files: object) -> None:
    with pytest.raises(WebComPyException, match=r"static CSS|static_css_files"):
        PrebuildManifest.from_dict(_sample_manifest_dict(static_css_files=bad_static_css_files))


def test_validate_prebuild_manifest_missing_hashed_css_files_fail_o1(tmp_path: Path) -> None:
    manifest = PrebuildManifest.from_dict(_sample_manifest_dict(), prebuilt_dir=tmp_path)
    pkg_dir = tmp_path / "public" / "_webcompy-app-package"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / manifest.wheel_filename).write_bytes(b"whl")
    app = WebComPyApp(root_component=SampleApp, config=WebComPyAppConfig())

    with pytest.raises(WebComPyException, match="Prebuilt UI CSS bundle not found"):
        validate_prebuild_manifest(manifest, app, serve_assets=True)

    _write_hashed_css_files(tmp_path / "public", ui_css_files=manifest.ui_css_files, static_css_files={})
    with pytest.raises(WebComPyException, match="Prebuilt static CSS file not found"):
        validate_prebuild_manifest(manifest, app, serve_assets=True)

    _write_hashed_css_files(tmp_path / "public")
    validate_prebuild_manifest(manifest, app, serve_assets=True)
