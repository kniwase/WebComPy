"""Shared output directory materialization helpers for SSG and prebuild."""

from __future__ import annotations

import os
import shutil
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from webcompy.ui._styles import get_styles_files
from webcompy_cli._pwa import (
    MANIFEST_FILENAME,
    SW_FILENAME,
    generate_sw,
    precache_entries_for_artifacts,
    serialize_manifest,
)
from webcompy_cli._secret_guard import assert_no_forbidden_secrets, scan_paths_for_secrets
from webcompy_cli._static_files import get_static_files
from webcompy_server._html import PYSCRIPT_VERSION, get_runtime_asset_prefix
from webcompy_server._runtime_assets import RUNTIME_URL_PREFIX, load_runtime_manifest, read_runtime_file

if TYPE_CHECKING:
    from webcompy.app._app import WebComPyApp
    from webcompy_cli._build import BuildArtifacts
    from webcompy_cli.config._build_config import WebComPyBuildConfig


def copy_static_files(
    static_files_dir: Path,
    out_dir: Path,
    *,
    relative_paths: tuple[str, ...] | None = None,
    verbose: bool = False,
    allow_secret_like_files: Sequence[str] = (),
) -> tuple[str, ...]:
    """Copy static files from ``static_files_dir`` into ``out_dir``.

    Args:
        static_files_dir: Source static files root directory.
        out_dir: Target output directory (``dist`` or ``public``).
        relative_paths: Optional pre-enumerated POSIX-relative paths to copy.
        verbose: Whether to print written file paths to stdout.
        allow_secret_like_files: Optional pinpoint allow-list patterns for the
            CLI secret file guard.

    Returns:
        Sorted tuple of copied POSIX-relative file paths.

    """
    resolved_paths = tuple(
        sorted(
            get_static_files(static_files_dir, allow_secret_like_files=allow_secret_like_files)
            if relative_paths is None
            else relative_paths
        )
    )
    assert_no_forbidden_secrets(
        scan_paths_for_secrets(resolved_paths, label="static_files_dir", allow_patterns=allow_secret_like_files)
    )
    for relative_path in resolved_paths:
        src = static_files_dir / relative_path
        dst = out_dir / relative_path
        if not (parent := dst.parent).exists():
            os.makedirs(parent, exist_ok=True)
        shutil.copy(src, dst)
        if verbose:
            print(dst)
    return resolved_paths


def materialize_build_assets(
    artifacts: BuildArtifacts,
    app_package_path: Path,
    out_dir: Path,
    *,
    verbose: bool = False,
) -> None:
    """Materialize wheels, local WASM/runtime assets, resources, worker scripts, and UI CSS in sorted order.

    Args:
        artifacts: Resolved build artifacts from ``resolve_build_artifacts()``.
        app_package_path: Root directory of the application package.
        out_dir: Target output directory (``dist`` or ``public``).
        verbose: Whether to print written file and directory paths to stdout.

    """
    scripts_dir = out_dir / "_webcompy-app-package"
    os.makedirs(scripts_dir, exist_ok=True)

    if artifacts.app_package_files:
        for filename, (content, _media_type) in sorted(artifacts.app_package_files.items()):
            dst = scripts_dir / filename
            dst.write_bytes(content)
            if verbose:
                print(dst)

    if artifacts.worker_script_files:
        worker_dir = out_dir / "_webcompy-worker"
        os.makedirs(worker_dir, exist_ok=True)
        for filename, (content, _media_type) in sorted(artifacts.worker_script_files.items()):
            dst = worker_dir / filename
            dst.write_bytes(content)
            if verbose:
                print(dst)

    if artifacts.wasm_asset_files:
        wasm_assets_dir = out_dir / "_webcompy-assets" / "packages"
        os.makedirs(wasm_assets_dir, exist_ok=True)
        for file_name, wheel_path in sorted(artifacts.wasm_asset_files.items()):
            dst = wasm_assets_dir / file_name
            shutil.copy(wheel_path, dst)
            if verbose:
                print(dst)

    if artifacts.runtime_asset_files:
        runtime_prefix = get_runtime_asset_prefix(PYSCRIPT_VERSION)
        for rel_path, src_path in sorted(artifacts.runtime_asset_files.items()):
            dst = out_dir / runtime_prefix / rel_path
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_path, dst)
            if verbose:
                print(dst)

    if artifacts.resource_allow_list:
        for rel_path in sorted(artifacts.resource_allow_list):
            src = app_package_path / rel_path
            dst = out_dir / "_webcompy-resource" / rel_path
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            if verbose:
                print(dst)

    framework_ui_dir = out_dir / "_webcompy-ui"
    framework_ui_dir.mkdir(exist_ok=True)
    for filename, content in sorted(get_styles_files().items()):
        if filename == "index.css" and artifacts.framework_ui_index_css is not None:
            content = artifacts.framework_ui_index_css
        (framework_ui_dir / filename).write_bytes(content)
    if verbose:
        print(framework_ui_dir)

    js_runtime_dir = out_dir / RUNTIME_URL_PREFIX
    js_runtime_dir.mkdir(exist_ok=True)
    for _logical_name, hashed_name in sorted(load_runtime_manifest().items()):
        dst = js_runtime_dir / hashed_name
        dst.write_bytes(read_runtime_file(hashed_name))
        if verbose:
            print(dst)


def write_pwa_outputs(
    build_config: WebComPyBuildConfig,
    app: WebComPyApp,
    artifacts: BuildArtifacts,
    out_dir: Path,
    *,
    precache_dir: Path | None,
    verbose: bool = False,
) -> None:
    """Write ``manifest.webmanifest`` and ``sw.js`` into ``out_dir``.

    Args:
        build_config: Application build configuration.
        app: Application instance whose ``base_url`` scopes the manifest.
        artifacts: Resolved build artifacts describing app version and runtime.
        out_dir: Target output directory (``dist`` or ``public``).
        precache_dir: Directory enumerated for precache entries, or ``None``.
        verbose: Whether to print written file paths to stdout.

    """
    manifest_path = out_dir / MANIFEST_FILENAME
    manifest_path.write_text(serialize_manifest(build_config.pwa, app.config.base_url), encoding="utf-8")
    if verbose:
        print(manifest_path)

    precache = precache_entries_for_artifacts(build_config.pwa, artifacts, dist_dir=precache_dir)
    sw_path = out_dir / SW_FILENAME
    sw_path.write_text(generate_sw(build_config.pwa, artifacts.app_version, precache), encoding="utf-8")
    if verbose:
        print(sw_path)
