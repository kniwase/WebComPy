from __future__ import annotations

import types
from pathlib import Path

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.elements import html
from webcompy.exception import WebComPyException
from webcompy_cli._build import resolve_build_artifacts
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._output import copy_static_files
from webcompy_cli._secret_guard import (
    DEFAULT_FORBIDDEN_SECRET_PATTERNS,
    assert_no_forbidden_archive_paths,
    is_forbidden_secret_path,
    scan_directory_for_secrets,
)
from webcompy_cli._static_files import get_static_files
from webcompy_cli._wheel_builder import make_bundled_wheel, make_wheel
from webcompy_cli.config import WebComPyBuildConfig, WorkerBuildConfig


@pytest.mark.parametrize(
    "path",
    [
        "connections.toml",
        "sub/connections.toml",
        ".webcompy/connections.toml",
        ".webcompy/anything.txt",
        ".env",
        ".env.local",
        ".env.production",
        "keys/rsa_key.p8",
        "certs/cert.PEM",
        "private.key",
        "bundle.pfx",
        "keystore.p12",
        "gcp-credentials.json",
        "nested/MyCredentialsFile.JSON",
    ],
)
def test_default_forbidden_secret_patterns_detected(path: str) -> None:
    assert DEFAULT_FORBIDDEN_SECRET_PATTERNS
    assert is_forbidden_secret_path(path) is True


@pytest.mark.parametrize(
    "path",
    [
        "fixtures/seed.db",
        "data/sample.sqlite",
        "data/sample.sqlite3",
        "app.py",
        "static/logo.png",
        "config.json",
    ],
)
def test_allowed_non_secret_paths_pass(path: str) -> None:
    assert is_forbidden_secret_path(path) is False


def test_scan_directory_prunes_venv_and_build_dirs_and_respects_allow_list(tmp_path: Path) -> None:
    pkg = tmp_path / "my_app"
    pkg.mkdir()
    # Non-shipped dirs that must be pruned
    (pkg / ".venv" / "lib" / "certifi").mkdir(parents=True)
    (pkg / ".venv" / "lib" / "certifi" / "cacert.pem").write_text("ca", encoding="utf-8")
    (pkg / ".webcompy-build").mkdir()
    (pkg / ".webcompy-build" / "secret.pem").write_text("k", encoding="utf-8")
    (pkg / ".staging-123").mkdir()
    (pkg / ".staging-123" / ".env").write_text("X=1", encoding="utf-8")
    # Allowed SQLite seed fixture
    (pkg / "fixtures").mkdir()
    (pkg / "fixtures" / "seed.db").write_bytes(b"sqlite")
    # Project-root connections.toml outside app_package_path
    (tmp_path / "connections.toml").write_text("[default]\n", encoding="utf-8")

    assert scan_directory_for_secrets(pkg, label="app_package_path") == []

    # Pinpoint opt-out permits fixture while still blocking real key
    (pkg / "fixtures" / "mock_credentials.json").write_text("{}", encoding="utf-8")
    (pkg / "prod_key.pem").write_text("SECRET", encoding="utf-8")

    violations = scan_directory_for_secrets(
        pkg,
        label="app_package_path",
        allow_patterns=("fixtures/mock_credentials.json",),
    )
    assert violations == ["app_package_path: prod_key.pem"]


def test_build_config_allow_secret_like_files_normalizes_and_rejects_bare_str(tmp_path: Path) -> None:
    @define_component()
    def TestApp(_ctx):
        return html.DIV({}, "ok")

    app_mod = types.ModuleType("dummy_secret_app")
    app_mod.__file__ = str(tmp_path / "dummy_secret_app" / "app.py")
    app_mod.app = WebComPyApp(root_component=TestApp, config=WebComPyAppConfig())  # type: ignore[attr-defined]

    cfg = WebComPyBuildConfig(app_mod, allow_secret_like_files=["fixtures/mock_credentials.json"])
    assert cfg.allow_secret_like_files == ("fixtures/mock_credentials.json",)
    assert not hasattr(WebComPyAppConfig(), "allow_secret_like_files")

    with pytest.raises(WebComPyException, match="allow_secret_like_files"):
        WebComPyBuildConfig(app_mod, allow_secret_like_files=".env.example")  # type: ignore[arg-type]


def test_static_files_and_copy_static_files_fail_closed(tmp_path: Path) -> None:
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    (static_dir / "ok.txt").write_text("hi", encoding="utf-8")
    (static_dir / ".env.production").write_text("SECRET=1", encoding="utf-8")
    out_dir = tmp_path / "dist"
    out_dir.mkdir()

    with pytest.raises(WebComPyCliException, match=r"\.env\.production"):
        get_static_files(static_dir)

    with pytest.raises(WebComPyCliException, match=r"\.env\.production"):
        copy_static_files(static_dir, out_dir)
    assert not (out_dir / ".env.production").exists()

    copied = copy_static_files(static_dir, out_dir, allow_secret_like_files=(".env.production",))
    assert ".env.production" in copied


def test_wheel_builder_direct_invocation_rejects_secret_entries(tmp_path: Path) -> None:
    pkg = tmp_path / "sample_pkg"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "connections.toml").write_text("[db]\n", encoding="utf-8")
    dest = tmp_path / "out"
    dest.mkdir()

    with pytest.raises(WebComPyException, match=r"connections\.toml"):
        make_wheel("sample_pkg", pkg, dest, "0.1.0", package_data={"sample_pkg": ["*.toml"]})
    assert list(dest.glob("*.whl")) == []

    with pytest.raises(WebComPyException, match=r"private\.p8"):
        make_bundled_wheel(
            "sample_pkg",
            [("sample_pkg", pkg)],
            dest,
            "0.1.0",
            extra_files=[("sample_pkg/keys/private.p8", b"KEY")],
        )
    assert list(dest.glob("*.whl")) == []

    # Direct allow-list check strips top-level archive dir
    assert_no_forbidden_archive_paths(
        ["sample_pkg/fixtures/mock_credentials.json"],
        allow_patterns=("fixtures/mock_credentials.json",),
    )


@pytest.mark.parametrize("runtime_mode", ["pyodide", "micropython-worker"])
def test_resolve_build_artifacts_fails_closed_for_app_and_external_worker(
    tmp_path: Path,
    runtime_mode: str,
) -> None:
    pkg = tmp_path / "my_web_app"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "app.py").write_text("", encoding="utf-8")
    (pkg / "static").mkdir()

    ext_worker = tmp_path / "ext_worker_pkg"
    ext_worker.mkdir()
    (ext_worker / "__init__.py").write_text("", encoding="utf-8")
    (ext_worker / "worker.py").write_text("def run(): return 1\n", encoding="utf-8")
    (ext_worker / "gcp-credentials.json").write_text("{}", encoding="utf-8")

    @define_component()
    def TestApp(_ctx):
        return html.DIV({}, "ok")

    from webcompy.worker import WebWorker

    app = WebComPyApp(root_component=TestApp, config=WebComPyAppConfig())
    app.workers.register(WebWorker("calc", entrypoint="ext_worker_pkg.worker:worker"))

    app_mod = types.ModuleType("my_web_app.app")
    app_mod.__file__ = str(pkg / "app.py")
    app_mod.app = app  # type: ignore[attr-defined]

    cfg = WebComPyBuildConfig(
        app_mod,
        runtime_mode=runtime_mode,  # type: ignore[arg-type]
        workers={"calc": WorkerBuildConfig(package_path=ext_worker)},
    )
    with pytest.raises(WebComPyCliException, match=r"worker:calc: gcp-credentials\.json"):
        resolve_build_artifacts(app, cfg)

    # Also test secret directly inside app_package_path
    (ext_worker / "gcp-credentials.json").unlink()
    (pkg / ".webcompy").mkdir()
    (pkg / ".webcompy" / "connections.toml").write_text("[db]\n", encoding="utf-8")
    with pytest.raises(WebComPyCliException, match=r"app_package_path: \.webcompy/connections\.toml"):
        resolve_build_artifacts(app, cfg)


def test_allow_secret_like_files_is_anchored_and_adapts_static_subdir(tmp_path: Path) -> None:
    from webcompy_cli._secret_guard import adapt_allow_patterns_for_subdir

    assert is_forbidden_secret_path(".env.example", allow_patterns=(".env.example",)) is False
    assert is_forbidden_secret_path("prod/sub/.env.example", allow_patterns=(".env.example",)) is True
    assert is_forbidden_secret_path("prod/sub/.env.example", allow_patterns=("**/.env.example",)) is False

    app_dir = tmp_path / "my_app"
    static_dir = app_dir / "static"
    static_dir.mkdir(parents=True)
    adapted = adapt_allow_patterns_for_subdir(
        ("static/fixtures/mock_credentials.json",),
        app_dir,
        static_dir,
    )
    assert is_forbidden_secret_path("fixtures/mock_credentials.json", allow_patterns=adapted) is False
    assert is_forbidden_secret_path("nested/fixtures/mock_credentials.json", allow_patterns=adapted) is True


def test_forbidden_webcompy_dir_is_case_insensitive() -> None:
    assert is_forbidden_secret_path(".WebComPy/tokens.json") is True
    assert is_forbidden_secret_path("sub/.WEBCOMPY/cache.txt") is True
