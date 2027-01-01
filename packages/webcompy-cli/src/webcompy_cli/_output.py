"""Shared output directory materialization helpers for SSG and prebuild."""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from webcompy.ui._styles import load_ui_styles_manifest, read_ui_style_file
from webcompy_cli._css_assets import STATIC_CSS_URL_PREFIX, substitute_static_html_placeholders
from webcompy_cli._pwa import (
    MANIFEST_FILENAME,
    SW_FILENAME,
    generate_sw,
    precache_entries_for_artifacts,
    serialize_manifest,
)
from webcompy_cli._secret_guard import assert_no_forbidden_secrets, scan_paths_for_secrets
from webcompy_cli._static_files import get_static_files
from webcompy_server._html import PYODIDE_VERSION, get_runtime_asset_prefix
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
    base_url: str = "/",
    ui_css_manifest: Mapping[str, str] | None = None,
) -> tuple[str, ...]:
    """Copy non-CSS static files from ``static_files_dir`` into ``out_dir``.

    Excludes ``.css`` files (which are emitted content-hashed under
    ``_webcompy-static/``) and replaces UI CSS placeholder tokens inside
    copied ``.html`` files.

    Args:
        static_files_dir: Source static files root directory.
        out_dir: Target output directory (``dist`` or ``public``).
        relative_paths: Optional pre-enumerated POSIX-relative paths to copy.
        verbose: Whether to print written file paths to stdout.
        allow_secret_like_files: Optional pinpoint allow-list patterns for the
            CLI secret file guard.
        base_url: Application base URL prefix used for placeholder resolution.
        ui_css_manifest: Optional logical-to-hashed UI CSS manifest override.

    Returns:
        Sorted tuple of copied POSIX-relative non-CSS file paths.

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
    copied: list[str] = []
    for relative_path in resolved_paths:
        if relative_path.lower().endswith(".css"):
            continue
        src = static_files_dir / relative_path
        dst = out_dir / relative_path
        if not (parent := dst.parent).exists():
            os.makedirs(parent, exist_ok=True)
        if relative_path.lower().endswith(".html"):
            raw = src.read_bytes()
            replaced = substitute_static_html_placeholders(
                raw,
                base_url=base_url,
                ui_css_manifest=ui_css_manifest,
            )
            dst.write_bytes(replaced)
        else:
            shutil.copy(src, dst)
        copied.append(relative_path)
        if verbose:
            print(dst)
    return tuple(copied)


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
        runtime_prefix = get_runtime_asset_prefix(PYODIDE_VERSION)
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
    ui_manifest = artifacts.ui_css_manifest if artifacts.ui_css_manifest is not None else load_ui_styles_manifest()
    for _logical_name, hashed_name in sorted(ui_manifest.items()):
        (framework_ui_dir / hashed_name).write_bytes(read_ui_style_file(hashed_name))
    if verbose:
        print(framework_ui_dir)

    if artifacts.static_css_files:
        static_css_dir = out_dir / STATIC_CSS_URL_PREFIX
        for hashed_rel, (content, _media_type) in sorted(artifacts.static_css_files.items()):
            dst = static_css_dir / hashed_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(content)
            if verbose:
                print(dst)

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
