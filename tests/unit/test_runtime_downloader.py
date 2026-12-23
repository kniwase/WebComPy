from __future__ import annotations

import hashlib
import pathlib
from unittest.mock import patch

import pytest

from webcompy_cli._runtime_downloader import (
    PYODIDE_RUNTIME_ASSETS,
    RuntimeDownloadError,
    download_runtime_assets,
    get_pyodide_runtime_assets,
)

FAKE_PYODIDE_DATA_MAP: dict[str, bytes] = {
    "pyodide-lock.json": b"pyodide-lock-data",
    "pyodide.mjs": b"pyodide-mjs-data",
    "pyodide.asm.wasm": b"pyodide-asm-wasm-data",
    "pyodide.asm.js": b"pyodide-asm-js-data",
    "pyodide.asm.mjs": b"pyodide-asm-mjs-data",
    "python_stdlib.zip": b"python-stdlib-data",
}


def _make_pyodide_mock():
    def mock(url: str, dest: pathlib.Path) -> bytes:
        dest.parent.mkdir(parents=True, exist_ok=True)
        filename = url.rsplit("/", 1)[-1]
        data = FAKE_PYODIDE_DATA_MAP.get(filename, b"unknown")
        dest.write_bytes(data)
        return data

    return mock


class TestPyodideAssetLists:
    def test_pyodide_runtime_assets(self):
        assert len(PYODIDE_RUNTIME_ASSETS) == 5
        assert "pyodide.mjs" in PYODIDE_RUNTIME_ASSETS
        assert "pyodide.asm.wasm" in PYODIDE_RUNTIME_ASSETS
        assert "pyodide.asm.mjs" in PYODIDE_RUNTIME_ASSETS
        assert "python_stdlib.zip" in PYODIDE_RUNTIME_ASSETS
        assert "pyodide-lock.json" in PYODIDE_RUNTIME_ASSETS

    def test_get_pyodide_runtime_assets_0_29(self):
        assets = get_pyodide_runtime_assets("0.29.3")
        assert len(assets) == 5
        assert "pyodide.asm.js" in assets
        assert "pyodide.asm.mjs" not in assets

    def test_get_pyodide_runtime_assets_314(self):
        assets = get_pyodide_runtime_assets("314.0.3")
        assert len(assets) == 5
        assert "pyodide.asm.mjs" in assets
        assert "pyodide.asm.js" not in assets


class TestDownloadRuntimeAssets:
    def test_downloads_only_five_pyodide_assets_0_29(self, tmp_path):
        modules_dir = tmp_path / ".webcompy_modules"

        with patch(
            "webcompy_cli._runtime_downloader._download_file",
            side_effect=_make_pyodide_mock(),
        ):
            results = download_runtime_assets("0.29.3", modules_dir)

        assert set(results.keys()) == {
            "pyodide/pyodide.mjs",
            "pyodide/pyodide.asm.wasm",
            "pyodide/pyodide.asm.js",
            "pyodide/python_stdlib.zip",
            "pyodide/pyodide-lock.json",
        }
        assert (modules_dir / "runtime-assets" / "0.29.3" / "pyodide" / "pyodide.mjs").is_file()

    def test_downloads_only_five_pyodide_assets_314(self, tmp_path):
        modules_dir = tmp_path / ".webcompy_modules"

        with patch(
            "webcompy_cli._runtime_downloader._download_file",
            side_effect=_make_pyodide_mock(),
        ):
            results = download_runtime_assets("314.0.3", modules_dir)

        assert set(results.keys()) == {
            "pyodide/pyodide.mjs",
            "pyodide/pyodide.asm.wasm",
            "pyodide/pyodide.asm.mjs",
            "pyodide/python_stdlib.zip",
            "pyodide/pyodide-lock.json",
        }
        assert "pyodide/pyodide.asm.js" not in results
        assert (modules_dir / "runtime-assets" / "314.0.3" / "pyodide" / "pyodide.asm.mjs").is_file()

    def test_copies_to_dest_dir(self, tmp_path):
        modules_dir = tmp_path / ".webcompy_modules"
        dest_dir = tmp_path / "output"

        with patch(
            "webcompy_cli._runtime_downloader._download_file",
            side_effect=_make_pyodide_mock(),
        ):
            results = download_runtime_assets("314.0.3", modules_dir, dest_dir)

        assert (dest_dir / "pyodide" / "pyodide.mjs").is_file()
        assert results["pyodide/pyodide.mjs"][0] == dest_dir / "pyodide" / "pyodide.mjs"

    def test_pyodide_assets_cached(self, tmp_path):
        modules_dir = tmp_path / ".webcompy_modules"
        download_counts = {"total": 0}

        def counting_mock(url, dest):
            download_counts["total"] += 1
            return _make_pyodide_mock()(url, dest)

        with patch("webcompy_cli._runtime_downloader._download_file", side_effect=counting_mock):
            download_runtime_assets("314.0.3", modules_dir)
            first_count = download_counts["total"]

        with patch("webcompy_cli._runtime_downloader._download_file", side_effect=counting_mock):
            download_runtime_assets("314.0.3", modules_dir)
            second_count = download_counts["total"] - first_count

        assert first_count == 5
        assert second_count == 0

    def test_sha256_for_all_assets(self, tmp_path):
        modules_dir = tmp_path / ".webcompy_modules"

        with patch(
            "webcompy_cli._runtime_downloader._download_file",
            side_effect=_make_pyodide_mock(),
        ):
            results = download_runtime_assets("314.0.3", modules_dir)

        for _filename, (path, sha256) in results.items():
            assert isinstance(sha256, str)
            assert len(sha256) == 64
            expected = hashlib.sha256(path.read_bytes()).hexdigest()
            assert sha256 == expected

    def test_download_failure_raises_error(self, tmp_path):
        modules_dir = tmp_path / ".webcompy_modules"

        with (
            patch(
                "webcompy_cli._runtime_downloader._download_file",
                side_effect=RuntimeDownloadError("Failed to download: network error"),
            ),
            pytest.raises(RuntimeDownloadError),
        ):
            download_runtime_assets("314.0.3", modules_dir)
