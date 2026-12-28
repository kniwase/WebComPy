from __future__ import annotations

import pathlib
import subprocess
import sys
from types import SimpleNamespace
from typing import Any, cast

import pytest

import e2e.conftest as e2e_conftest
import e2e.core.conftest as e2e_core_conftest
from webcompy_server._html import PYODIDE_VERSION

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _fake_config(include_cdn: bool) -> pytest.Config:
    return cast(
        "pytest.Config",
        SimpleNamespace(getoption=lambda name, default=False: include_cdn if name == "--include-cdn" else default),
    )


class TestIsPyodideCacheEnabled:
    def test_disabled_when_env_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("WEBCOMPY_E2E_PYODIDE_CACHE_DIR", raising=False)
        monkeypatch.delenv("WEBCOMPY_RUN_E2E_CDN", raising=False)
        assert not e2e_conftest._is_pyodide_cache_enabled()

    def test_disabled_when_env_blank(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("WEBCOMPY_E2E_PYODIDE_CACHE_DIR", "   ")
        monkeypatch.delenv("WEBCOMPY_RUN_E2E_CDN", raising=False)
        assert not e2e_conftest._is_pyodide_cache_enabled()

    def test_enabled_when_env_set(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("WEBCOMPY_E2E_PYODIDE_CACHE_DIR", "/tmp/pyodide-cache")
        monkeypatch.delenv("WEBCOMPY_RUN_E2E_CDN", raising=False)
        assert e2e_conftest._is_pyodide_cache_enabled()
        assert e2e_conftest._is_pyodide_cache_enabled(_fake_config(include_cdn=False))

    def test_disabled_when_run_e2e_cdn(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("WEBCOMPY_E2E_PYODIDE_CACHE_DIR", "/tmp/pyodide-cache")
        monkeypatch.setenv("WEBCOMPY_RUN_E2E_CDN", "1")
        assert not e2e_conftest._is_pyodide_cache_enabled()

    def test_disabled_when_include_cdn_option(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("WEBCOMPY_E2E_PYODIDE_CACHE_DIR", "/tmp/pyodide-cache")
        monkeypatch.delenv("WEBCOMPY_RUN_E2E_CDN", raising=False)
        assert not e2e_conftest._is_pyodide_cache_enabled(_fake_config(include_cdn=True))


class TestContentTypeForPyodideAsset:
    @pytest.mark.parametrize(
        ("filename", "expected"),
        [
            ("pyodide.mjs", "application/javascript"),
            ("pyodide.asm.js", "application/javascript"),
            ("pyodide.asm.wasm", "application/wasm"),
            ("pyodide-lock.json", "application/json"),
            ("python_stdlib.zip", "application/octet-stream"),
            ("some-package-1.0-py3-none-any.whl", "application/octet-stream"),
            ("unknown.bin", "application/octet-stream"),
        ],
    )
    def test_content_type_mapping(self, filename: str, expected: str) -> None:
        assert e2e_conftest._content_type_for_pyodide_asset(filename) == expected


class TestResolvePyodideCachePaths:
    def test_valid_paths(self, tmp_path: pathlib.Path) -> None:
        runtime_path, wheel_path = e2e_conftest._resolve_pyodide_cache_paths(
            tmp_path,
            "314.0.3",
            "pyodide.mjs",
        )
        assert runtime_path == tmp_path / "runtime-assets" / "314.0.3" / "pyodide" / "pyodide.mjs"
        assert wheel_path == tmp_path / "pyodide-packages" / "314.0.3" / "pyodide.mjs"

    def test_rejects_parent_traversal(self, tmp_path: pathlib.Path) -> None:
        with pytest.raises(ValueError):
            e2e_conftest._resolve_pyodide_cache_paths(tmp_path, "314.0.3", "../escape.whl")

    def test_rejects_nested_parent_traversal(self, tmp_path: pathlib.Path) -> None:
        with pytest.raises(ValueError):
            e2e_conftest._resolve_pyodide_cache_paths(tmp_path, "314.0.3", "packages/../../escape.whl")

    def test_rejects_absolute_path(self, tmp_path: pathlib.Path) -> None:
        with pytest.raises(ValueError):
            e2e_conftest._resolve_pyodide_cache_paths(tmp_path, "314.0.3", "/etc/passwd")


class TestLoadOrFetchPyodideAsset:
    def test_hits_runtime_assets_cache_without_network(
        self, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        runtime_path, _ = e2e_conftest._resolve_pyodide_cache_paths(tmp_path, "314.0.3", "pyodide.mjs")
        runtime_path.parent.mkdir(parents=True)
        runtime_path.write_bytes(b"runtime")

        def _unexpected_fetch(*args: Any, **kwargs: Any) -> bytes:
            raise AssertionError("network should not be used on runtime cache hit")

        monkeypatch.setattr(e2e_conftest, "_urlopen_with_retry", _unexpected_fetch)
        data = e2e_conftest._load_or_fetch_pyodide_asset(
            "https://cdn.jsdelivr.net/pyodide/v314.0.3/full/pyodide.mjs",
            tmp_path,
            "314.0.3",
            "pyodide.mjs",
        )
        assert data == b"runtime"

    def test_hits_pyodide_packages_cache_without_network(
        self, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _, wheel_path = e2e_conftest._resolve_pyodide_cache_paths(tmp_path, "314.0.3", "wheel.whl")
        wheel_path.parent.mkdir(parents=True)
        wheel_path.write_bytes(b"wheel-cache")

        def _unexpected_fetch(*args: Any, **kwargs: Any) -> bytes:
            raise AssertionError("network should not be used on wheel cache hit")

        monkeypatch.setattr(e2e_conftest, "_urlopen_with_retry", _unexpected_fetch)
        data = e2e_conftest._load_or_fetch_pyodide_asset(
            "https://cdn.jsdelivr.net/pyodide/v314.0.3/full/wheel.whl",
            tmp_path,
            "314.0.3",
            "wheel.whl",
        )
        assert data == b"wheel-cache"

    def test_fetches_on_miss_writes_atomically_and_caches(
        self, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls: list[tuple[str, float]] = []

        def _fake_fetch(url: str, *, timeout: float) -> bytes:
            calls.append((url, timeout))
            return b"downloaded-wheel"

        monkeypatch.setattr(e2e_conftest, "_urlopen_with_retry", _fake_fetch)
        url = "https://cdn.jsdelivr.net/pyodide/v314.0.3/full/pkg-1.0.whl"
        first = e2e_conftest._load_or_fetch_pyodide_asset(url, tmp_path, "314.0.3", "pkg-1.0.whl")
        second = e2e_conftest._load_or_fetch_pyodide_asset(url, tmp_path, "314.0.3", "pkg-1.0.whl")

        assert first == b"downloaded-wheel"
        assert second == b"downloaded-wheel"
        assert calls == [(url, 120)]
        _, wheel_path = e2e_conftest._resolve_pyodide_cache_paths(tmp_path, "314.0.3", "pkg-1.0.whl")
        assert wheel_path.read_bytes() == b"downloaded-wheel"
        assert [entry.name for entry in wheel_path.parent.iterdir()] == ["pkg-1.0.whl"]


class TestWarmPyodideCacheScript:
    def test_print_version(self) -> None:
        script = PROJECT_ROOT / "scripts" / "warm_pyodide_cache.py"
        result = subprocess.run(
            [sys.executable, str(script), "--print-version"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0
        assert result.stdout.strip() == PYODIDE_VERSION


class TestSeedRuntimeCache:
    def test_replaces_dangling_symlink(self, tmp_path: pathlib.Path) -> None:
        cache_dir = tmp_path / "cache"
        source = cache_dir / "runtime-assets" / "314.0.3" / "pyodide"
        source.mkdir(parents=True)
        (source / "pyodide.mjs").write_bytes(b"ok")

        target_modules_dir = tmp_path / "app" / ".webcompy_modules"
        target = target_modules_dir / "runtime-assets" / "314.0.3" / "pyodide"
        target.parent.mkdir(parents=True)
        target.symlink_to(tmp_path / "nonexistent-old-cache")
        assert target.is_symlink()
        assert not target.exists()

        e2e_core_conftest._seed_runtime_cache(target_modules_dir, cache_dir, "314.0.3")

        assert target.is_symlink()
        assert target.exists()
        assert target.resolve() == source.resolve()
        assert (target / "pyodide.mjs").read_bytes() == b"ok"
