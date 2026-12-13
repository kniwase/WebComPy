from __future__ import annotations

import hashlib
import io
import json
import pathlib
import zipfile
from unittest.mock import patch

from webcompy_cli._lockfile import LOCKFILE_VERSION, resolve_lockfile, verify_and_update_runtime_assets
from webcompy_cli._runtime_downloader import (
    MICROPYTHON_RUNTIME_ASSETS,
    download_pyscript_bundle,
    download_runtime_assets,
)

FAKE_PYODIDE_ASSETS = {
    "pyodide-lock.json": b"pyodide-lock-data",
    "pyodide.mjs": b"pyodide-mjs-data",
    "pyodide.asm.wasm": b"pyodide-asm-wasm-data",
    "pyodide.asm.mjs": b"pyodide-asm-mjs-data",
    "python_stdlib.zip": b"python-stdlib-data",
}

FAKE_OFFLINE_ENTRIES = {
    "offline/pyscript/core.js": b"core-js-bytes",
    "offline/pyscript/core.css": b"core-css-bytes",
    "offline/pyscript/core-7nKZylPm.js": b"core-chunk-bytes",
    "offline/pyscript/mpy-BC-zLHrK.js": b"mpy-bootstrap-bytes",
    "offline/pyscript/micropython/micropython.mjs": b"micropython-mjs-bytes",
    "offline/pyscript/micropython/micropython.wasm": b"micropython-wasm-bytes",
    "offline/pyscript/micropython/micropython.mjs.map": b"excluded-mpy-map",
    "offline/pyscript/micropython/extra.js": b"excluded-mpy-extra",
    "offline/pyscript/pyodide/pyodide.mjs": b"excluded-pyodide-nested",
}


def _make_offline_zip_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for arc_name, payload in FAKE_OFFLINE_ENTRIES.items():
            zf.writestr(arc_name, payload)
    return buf.getvalue()


def _fake_download_factory(counter: dict[str, int]):
    def _mock(url: str, dest: pathlib.Path) -> bytes:
        counter["calls"] = counter.get("calls", 0) + 1
        dest.parent.mkdir(parents=True, exist_ok=True)
        if "offline_" in url:
            data = _make_offline_zip_bytes()
        else:
            filename = url.rsplit("/", 1)[-1]
            data = FAKE_PYODIDE_ASSETS.get(filename, b"pyodide-extra")
        dest.write_bytes(data)
        return data

    return _mock


def test_download_pyscript_bundle_backfills_and_filters_by_mode(tmp_path: pathlib.Path) -> None:
    modules_dir = tmp_path / ".webcompy_modules"
    counts: dict[str, int] = {}

    with patch("webcompy_cli._runtime_downloader._download_file", side_effect=_fake_download_factory(counts)):
        pyodide_res = download_pyscript_bundle("2026.7.3", modules_dir)
        assert "core.js" in pyodide_res
        assert "mpy-BC-zLHrK.js" in pyodide_res
        for rel in MICROPYTHON_RUNTIME_ASSETS:
            assert rel not in pyodide_res
        assert counts["calls"] == 1

        # Second pyodide call stays warm
        pyodide_cached = download_pyscript_bundle("2026.7.3", modules_dir, include_micropython=False)
        assert set(pyodide_cached) == set(pyodide_res)
        assert counts["calls"] == 1

        # Hybrid call backfills micropython/* automatically
        hybrid_res = download_pyscript_bundle("2026.7.3", modules_dir, include_micropython=True)
        assert counts["calls"] == 2
        for rel in MICROPYTHON_RUNTIME_ASSETS:
            assert rel in hybrid_res
            assert hybrid_res[rel][0].is_file()
        assert "micropython/micropython.mjs.map" not in hybrid_res
        assert "micropython/extra.js" not in hybrid_res

        # Next hybrid call is warm with zero downloads
        hybrid_cached = download_pyscript_bundle("2026.7.3", modules_dir, include_micropython=True)
        assert counts["calls"] == 2
        assert set(hybrid_cached) == set(hybrid_res)

        # Pyodide call on the shared cache excludes micropython/* even when cached on disk
        pyodide_after_hybrid = download_pyscript_bundle("2026.7.3", modules_dir, include_micropython=False)
        assert counts["calls"] == 2
        for rel in MICROPYTHON_RUNTIME_ASSETS:
            assert rel not in pyodide_after_hybrid


def test_download_runtime_assets_and_lockfile_verify_micropython(tmp_path: pathlib.Path) -> None:
    modules_dir = tmp_path / ".webcompy_modules"
    lock_path = tmp_path / "webcompy-lock.json"
    dest_dir = tmp_path / "dist_assets"
    counts: dict[str, int] = {}

    with (
        patch("webcompy_cli._runtime_downloader._download_file", side_effect=_fake_download_factory(counts)),
        patch(
            "webcompy_cli._lockfile.fetch_pyodide_lock",
            return_value={"packages": {}},
        ),
    ):
        lockfile, errors, _warnings = resolve_lockfile(
            [],
            "2026.7.3",
            lock_path,
            modules_dir,
            runtime_serving="local",
            include_micropython=True,
        )
        assert errors == []
        assert lockfile is not None
        assert "micropython.mjs" in lockfile.runtime_assets
        assert "micropython.wasm" in lockfile.runtime_assets

        runtime_results = download_runtime_assets(
            "314.0.3",
            "2026.7.3",
            modules_dir,
            dest_dir=dest_dir,
            include_micropython=True,
        )
        assert (dest_dir / "micropython" / "micropython.mjs").read_bytes() == b"micropython-mjs-bytes"
        assert (dest_dir / "micropython" / "micropython.wasm").read_bytes() == b"micropython-wasm-bytes"
        verify_and_update_runtime_assets(runtime_results, lockfile, "2026.7.3", lock_path)

    saved = json.loads(lock_path.read_text(encoding="utf-8"))
    assert saved["version"] == LOCKFILE_VERSION == 2
    assert saved["runtime_assets"]["micropython.mjs"]["sha256"] == hashlib.sha256(b"micropython-mjs-bytes").hexdigest()
    assert (
        saved["runtime_assets"]["micropython.wasm"]["sha256"] == hashlib.sha256(b"micropython-wasm-bytes").hexdigest()
    )


def test_resolve_lockfile_backfills_micropython_preserving_pinned_hashes(tmp_path: pathlib.Path) -> None:
    from webcompy_cli._lockfile import (
        Lockfile,
        RuntimeAssetEntry,
        save_lockfile,
    )
    from webcompy_cli._pyodide_lock import get_pyodide_version

    pyscript_version = "2026.7.3"
    pyodide_version = get_pyodide_version(pyscript_version)
    modules_dir = tmp_path / ".webcompy_modules"
    modules_dir.mkdir(parents=True, exist_ok=True)
    lock_path = tmp_path / "webcompy-lock.json"

    existing = Lockfile(
        pyodide_version=pyodide_version,
        pyscript_version=pyscript_version,
        wasm_serving="local",
        runtime_serving="local",
        runtime_assets={
            "core.js": RuntimeAssetEntry(url="https://example.invalid/offline.zip", sha256="pinned-core-hash"),
        },
        standalone=True,
    )
    save_lockfile(existing, lock_path)

    with patch("webcompy_cli._lockfile.generate_lockfile", side_effect=AssertionError("should not regenerate")):
        resolved, errors, warnings = resolve_lockfile(
            [],
            pyscript_version,
            lock_path,
            modules_dir,
            wasm_serving="local",
            runtime_serving="local",
            standalone=True,
            include_micropython=True,
        )

    assert errors == []
    assert warnings == []
    assert resolved is not None
    assert resolved.runtime_assets["core.js"].sha256 == "pinned-core-hash"
    assert "micropython.mjs" in resolved.runtime_assets
    assert "micropython.wasm" in resolved.runtime_assets

    persisted = json.loads(lock_path.read_text(encoding="utf-8"))
    assert persisted["runtime_assets"]["core.js"]["sha256"] == "pinned-core-hash"
    assert persisted["runtime_assets"]["micropython.mjs"]["sha256"] is None
    assert persisted["runtime_assets"]["micropython.wasm"]["sha256"] is None


def test_lock_command_forwards_include_micropython_by_runtime_mode(tmp_path: pathlib.Path) -> None:
    import types

    from webcompy.app import WebComPyApp
    from webcompy.components import define_component
    from webcompy.elements import html
    from webcompy_cli._lock import lock_command
    from webcompy_cli._lockfile import Lockfile
    from webcompy_cli.config._build_config import WebComPyBuildConfig

    @define_component()
    def LockModeRoot(_ctx):
        return html.DIV({}, "ok")

    pkg_dir = tmp_path / "lock_mode_app"
    pkg_dir.mkdir()
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    app = WebComPyApp(root_component=LockModeRoot)
    fake_mod = types.SimpleNamespace(__file__=str(pkg_dir / "app.py"), app=app)

    for mode, expected_flag in (("pyodide", False), ("micropython-worker", True)):
        cfg = WebComPyBuildConfig(fake_mod, dependencies=[], runtime_mode=mode)  # type: ignore[arg-type]
        captured: dict[str, object] = {}

        def _fake_resolve(deps, pyscript_ver, lock_path, modules_dir, *, _captured=captured, **kwargs):
            _captured["include_micropython"] = kwargs.get("include_micropython")
            return Lockfile(pyodide_version="314.0.3", pyscript_version=pyscript_ver), [], []

        with (
            patch("webcompy_cli._lock.get_params", return_value=("lock", {})),
            patch("webcompy_cli._lock.discover_config", return_value=cfg),
            patch("webcompy_cli._lock.ensure_webcompy_modules_dir"),
            patch("webcompy_cli._lock.resolve_lockfile", side_effect=_fake_resolve),
        ):
            lock_command()

        assert captured["include_micropython"] is expected_flag
