"""Build artifact resolution for the dev server, SSG, and wheel packaging."""

from __future__ import annotations

import hashlib
import pathlib
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory

from webcompy.app._app import WebComPyApp
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._lockfile import (
    LOCKFILE_NAME,
    _norm_pkg_name,
    get_all_wasm_packages,
    get_bundled_deps,
    get_cdn_pure_python_package_names,
    get_wasm_package_names,
    get_worker_bundled_deps,
    get_worker_cdn_pure_python_package_names,
    get_worker_wasm_package_names,
    resolve_lockfile,
    validate_local_environment,
    verify_and_update_runtime_assets,
)
from webcompy_cli._lockfile_sync import (
    resolve_dependencies,
    resolve_worker_dependencies,
    resolve_worker_package_layouts,
)
from webcompy_cli._pyodide_downloader import (
    PyodideDownloadError,
    download_pyodide_wheel,
    download_wasm_wheels,
    extract_wheel,
)
from webcompy_cli._pyodide_lock import PYODIDE_LOCK_URL_TEMPLATE
from webcompy_cli._runtime_downloader import RuntimeDownloadError, download_runtime_assets
from webcompy_cli._utils import (
    ensure_webcompy_modules_dir,
    generate_app_version,
    get_webcompy_packge_dir,
)
from webcompy_cli._wheel_builder import (
    make_browser_webcompy_wheel,
    make_browser_webcompy_zip,
    make_webcompy_app_package,
    make_webcompy_app_zip,
    make_worker_deps_zip,
    make_worker_webcompy_zip,
)
from webcompy_cli._workers import (
    EXECUTOR_WORKER_NAME,
    _worker_slug,
    resolve_worker_scripts,
)
from webcompy_cli.config._build_config import WebComPyBuildConfig
from webcompy_server import configure_server_context
from webcompy_server._html import PYODIDE_VERSION
from webcompy_server.ports._resource import ServerResourcePort

_DEFAULT_INCLUDE_PATTERNS: list[str] = [
    "**/*.html",
    "**/*.css",
    "**/*.md",
    "**/*.svg",
    "**/*.txt",
]

_ALWAYS_EXCLUDED_NAMES: frozenset[str] = frozenset(
    {"__pycache__", ".git", ".venv", "venv", ".webcompy_modules", ".webcompy-build"}
)
_ALWAYS_EXCLUDED_SUFFIXES: frozenset[str] = frozenset({".pyc", ".tmp"})


def _build_output_exclude_prefixes(build_config: WebComPyBuildConfig) -> tuple[str, ...]:
    pkg_resolved = build_config.app_package_path.resolve()
    prefixes: list[str] = []
    for raw in (build_config.prebuild_dir, build_config.dist):
        if not raw or not raw.strip():
            continue
        candidate = pathlib.Path(raw)
        target = candidate.resolve() if candidate.is_absolute() else (pkg_resolved / candidate).resolve()
        if target == pkg_resolved:
            continue
        try:
            rel = target.relative_to(pkg_resolved).as_posix()
        except ValueError:
            continue
        if rel and rel != ".":
            prefixes.append(rel.strip("/"))
    return tuple(dict.fromkeys(prefixes))


def _is_excluded_rel_path(rel_posix: str, extra_excluded_prefixes: tuple[str, ...] = ()) -> bool:
    parts = rel_posix.split("/")
    if _ALWAYS_EXCLUDED_NAMES.intersection(parts):
        return True
    if any(p.startswith(".staging-") or (p.startswith(".") and ".staging-" in p) for p in parts):
        return True
    return any(rel_posix == prefix or rel_posix.startswith(prefix + "/") for prefix in extra_excluded_prefixes)


def _matches_pattern(rel_posix: str, pattern: str) -> bool:
    """Match a POSIX-relative path against a glob pattern. ``**/`` at the start is treated as "zero or more path components" (matching files at any depth, including the package root), and trailing ``/**`` matches any descendant path beneath the prefix; otherwise pure ``pathlib`` glob semantics apply."""
    rel_path = Path(rel_posix)
    if pattern.startswith("**/"):
        suffix = pattern[3:]
        # Match root-level and nested paths against the suffix only.
        if rel_path.match(suffix):
            return True
        # Pathlib's ``match`` requires a directory for ``**``; allow the
        # suffix to also match by basename via a multi-component prefix.
        suffix_name = suffix.split("/")[-1]
        return "/" not in suffix and rel_path.match(suffix_name)
    if pattern.endswith("/**"):
        prefix = pattern[:-3].strip("/")
        return rel_posix == prefix or rel_posix.startswith(prefix + "/")
    return rel_path.match(pattern)


def _detect_resources(
    app_package_path: Path,
    include_patterns: list[str] | None,
    exclude_patterns: list[str] | None,
    *,
    extra_excluded_prefixes: tuple[str, ...] = (),
) -> frozenset[str]:
    """Walk ``app_package_path`` and return POSIX-relative paths whose filenames match the include patterns and don't match any exclude rule."""
    if include_patterns is None:
        include_patterns = _DEFAULT_INCLUDE_PATTERNS
    if include_patterns == []:
        return frozenset()

    found: set[str] = set()
    for path in app_package_path.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(app_package_path).as_posix()
        if _is_excluded_rel_path(rel, extra_excluded_prefixes):
            continue
        if path.suffix in _ALWAYS_EXCLUDED_SUFFIXES:
            continue
        if exclude_patterns and any(_matches_pattern(rel, pat) for pat in exclude_patterns):
            continue
        if any(_matches_pattern(rel, pat) for pat in include_patterns):
            found.add(rel)
    return frozenset(found)


_CSS_IMPORT_RE = re.compile(r'(@import\s+url\(\s*)(["\'])\./([^"\'?#)]+)(\2\s*\)\s*;)')


def _compute_asset_hashes(
    static_files_dir: pathlib.Path | None,
    *,
    allow_secret_like_files: tuple[str, ...] = (),
) -> tuple[dict[str, str], bytes]:
    from webcompy.ui._styles import get_styles_files
    from webcompy_cli._static_files import get_static_files

    hashes: dict[str, str] = {}
    styles_files = get_styles_files()
    for name, content in styles_files.items():
        if name == "index.css":
            continue
        hashes[f"_webcompy-ui/{name}"] = hashlib.sha256(content).hexdigest()[:8]

    raw_index = styles_files.get("index.css", b"").decode("utf-8")

    def _rewrite_import(match: re.Match[str]) -> str:
        prefix, quote, target, suffix = match.groups()
        digest = hashes.get(f"_webcompy-ui/{target}")
        if digest is None:
            return match.group(0)
        return f"{prefix}{quote}./{target}?v={digest}{suffix}"

    rewritten_index_bytes = _CSS_IMPORT_RE.sub(_rewrite_import, raw_index).encode("utf-8")
    if "index.css" in styles_files:
        hashes["_webcompy-ui/index.css"] = hashlib.sha256(rewritten_index_bytes).hexdigest()[:8]

    if static_files_dir is not None and static_files_dir.is_dir():
        for rel_path in get_static_files(static_files_dir, allow_secret_like_files=allow_secret_like_files):
            file_bytes = (static_files_dir / rel_path).read_bytes()
            hashes[rel_path.lstrip("/")] = hashlib.sha256(file_bytes).hexdigest()[:8]

    return hashes, rewritten_index_bytes


def _compute_resource_version(
    app_package_path: pathlib.Path,
    resource_allow_list: frozenset[str] | None,
) -> str | None:
    if not resource_allow_list:
        return None
    digest = hashlib.sha256()
    has_entry = False
    for rel_path in sorted(resource_allow_list):
        target = app_package_path / rel_path
        if not target.is_file():
            continue
        file_hash = hashlib.sha256(target.read_bytes()).hexdigest()
        digest.update(f"{rel_path}:{file_hash}\n".encode())
        has_entry = True
    return digest.hexdigest()[:8] if has_entry else None


@dataclass
class BuildArtifacts:
    app_version: str
    wheel_filename: str
    fw_wheel_filename: str = ""
    extra_wheel_filenames: list[str] | None = None
    pyodide_package_names: list[str] = field(default_factory=list)
    wasm_local_urls: dict[str, str] | None = None
    lockfile_url: str | None = None
    runtime_serving: str = "cdn"
    app_package_files: dict[str, tuple[bytes, str]] | None = None
    wasm_asset_files: dict[str, pathlib.Path] | None = None
    runtime_asset_files: dict[str, pathlib.Path] | None = None
    resource_allow_list: frozenset[str] | None = None
    resource_version: str | None = None
    asset_hashes: dict[str, str] | None = None
    framework_ui_index_css: bytes | None = None
    worker_script_files: dict[str, tuple[bytes, str]] | None = None
    worker_script_map: dict[str, str] | None = None
    worker_packages: dict[str, list[str]] | None = None
    worker_dep_archives: dict[str, str] | None = None
    worker_fw_archives: dict[str, str] | None = None
    worker_lockfile_url: str | None = None
    dist_dir: pathlib.Path | None = None
    dev_mode: bool = False
    cdn_temp_dir_obj: TemporaryDirectory | None = None


def resolve_build_artifacts(
    app: WebComPyApp,
    build_config: WebComPyBuildConfig,
    *,
    dev_mode: bool = False,
    dist_dir: pathlib.Path | None = None,
) -> BuildArtifacts:
    from webcompy_cli._secret_guard import (
        assert_no_forbidden_secrets,
        scan_directory_for_secrets,
        scan_paths_for_secrets,
    )

    build_config.pwa.validate(
        app_package_path=build_config.app_package_path,
        static_files_dir=build_config.static_files_dir,
    )
    extra_excluded_prefixes = _build_output_exclude_prefixes(build_config)
    allow_secret_like_files = build_config.allow_secret_like_files
    violations: list[str] = []
    violations.extend(
        scan_directory_for_secrets(
            build_config.app_package_path,
            label="app_package_path",
            allow_patterns=allow_secret_like_files,
            extra_excluded_prefixes=extra_excluded_prefixes,
        )
    )
    static_dir_candidate = (build_config.app_package_path / build_config.static_files_dir).resolve()
    if static_dir_candidate.is_dir():
        try:
            static_dir_candidate.relative_to(build_config.app_package_path.resolve())
            is_inside_app_pkg = True
        except ValueError:
            is_inside_app_pkg = False
        if not is_inside_app_pkg:
            violations.extend(
                scan_directory_for_secrets(
                    static_dir_candidate,
                    label="static_files_dir",
                    allow_patterns=allow_secret_like_files,
                )
            )
    resource_allow_list = _detect_resources(
        build_config.app_package_path,
        build_config.resources,
        build_config.resource_exclude,
        extra_excluded_prefixes=extra_excluded_prefixes,
    )
    violations.extend(
        scan_paths_for_secrets(
            resource_allow_list,
            label="resource_allow_list",
            allow_patterns=allow_secret_like_files,
        )
    )
    worker_layouts = resolve_worker_package_layouts(build_config, app=app)
    for worker_name, layout in sorted(worker_layouts.items()):
        violations.extend(
            scan_directory_for_secrets(
                layout.pkg_dir,
                label=f"worker:{worker_name}",
                allow_patterns=allow_secret_like_files,
            )
        )
    assert_no_forbidden_secrets(violations)

    resource_port = ServerResourcePort(
        app_package_path=build_config.app_package_path,
        allow_list=resource_allow_list,
    )
    configure_server_context(app, resource_port=resource_port)
    print(
        f"Detected {len(resource_allow_list)} resource file(s)",
        file=sys.stderr,
        flush=True,
    )

    modules_dir = build_config.app_package_path / ".webcompy_modules"
    ensure_webcompy_modules_dir(modules_dir)
    resolve_dependencies(build_config)
    assert build_config.dependencies is not None
    worker_dependencies = resolve_worker_dependencies(build_config, app=app)

    resolved_wasm_serving = build_config.wasm_serving or "cdn"
    resolved_runtime_serving = build_config.runtime_serving or "cdn"
    worker_registry = getattr(app, "_worker_registry", None)
    if worker_registry is not None and (resolved_wasm_serving == "local" or build_config.standalone):
        for worker in sorted(worker_registry, key=lambda w: w.name):
            raw_worker_cfg = getattr(worker, "config", None)
            if isinstance(raw_worker_cfg, Mapping) and raw_worker_cfg.get("packages"):
                print(
                    f"Warning: WebWorker {worker.name!r} specifies 'packages' in WebWorker.config while "
                    "wasm_serving='local' or standalone=True. Declare worker packages in WebComPyBuildConfig.workers "
                    "so local wheel resolution and offline serving apply.",
                    file=sys.stderr,
                    flush=True,
                )

    lockfile_kwargs: dict = {
        "wasm_serving": resolved_wasm_serving,
        "runtime_serving": resolved_runtime_serving,
        "standalone": build_config.standalone,
    }
    if worker_dependencies:
        lockfile_kwargs["worker_dependencies"] = worker_dependencies
    lockfile, lockfile_errors, lockfile_warnings = resolve_lockfile(
        build_config.dependencies,
        PYODIDE_VERSION,
        build_config.app_package_path / LOCKFILE_NAME,
        modules_dir,
        **lockfile_kwargs,
    )
    for warning in lockfile_warnings:
        print(f"Warning: {warning}", file=sys.stderr, flush=True)
    for err in lockfile_errors:
        print(f"Error: {err}", file=sys.stderr, flush=True)

    if lockfile is not None:
        env_errors, env_warnings = validate_local_environment(lockfile, serve_all_deps=build_config.serve_all_deps)
        for warning in env_warnings:
            print(f"Warning: {warning}", file=sys.stderr, flush=True)
        for err in env_errors:
            print(f"Error: {err}", file=sys.stderr, flush=True)
        lockfile_errors.extend(env_errors)

    if lockfile_errors:
        print("Build failed due to lock file errors. Fix the above issues and try again.", file=sys.stderr)
        sys.exit(1)

    bundled_deps = get_bundled_deps(lockfile, serve_all_deps=build_config.serve_all_deps)
    wasm_package_names = get_wasm_package_names(lockfile)

    base_url = app.config.base_url
    wasm_local_urls: dict[str, str] = {}
    wasm_asset_files: dict[str, pathlib.Path] = {}
    lockfile_url: str | None = None
    worker_lockfile_url: str | None = None

    if resolved_wasm_serving == "local" and lockfile is not None:
        pyodide_version = lockfile.pyodide_version
        template_lock_url = PYODIDE_LOCK_URL_TEMPLATE.format(version=pyodide_version)
        all_wasm_packages = get_all_wasm_packages(lockfile)
        if all_wasm_packages:
            downloaded_paths = download_wasm_wheels(lockfile, modules_dir)
            for name, entry in all_wasm_packages.items():
                if entry.file_name and entry.sha256:
                    wasm_local_urls[name] = f"{base_url}_webcompy-assets/packages/{entry.file_name}"
                    if name in downloaded_paths:
                        wasm_asset_files[entry.file_name] = downloaded_paths[name]
        if wasm_package_names:
            lockfile_url = template_lock_url
        if any(get_worker_wasm_package_names(lockfile, w_name) for w_name in lockfile.workers):
            worker_lockfile_url = template_lock_url

    runtime_asset_files: dict[str, pathlib.Path] = {}
    cdn_temp_dir_obj: TemporaryDirectory | None = None
    if resolved_runtime_serving == "local":
        try:
            runtime_results = download_runtime_assets(
                lockfile.pyodide_version if lockfile else PYODIDE_VERSION,
                modules_dir,
                lock_file=lockfile,
            )
            if lockfile is not None:
                verify_and_update_runtime_assets(
                    runtime_results,
                    lockfile,
                    build_config.app_package_path / LOCKFILE_NAME,
                )
            for rel_path, (asset_path, _sha256) in runtime_results.items():
                runtime_asset_files[rel_path] = asset_path
        except RuntimeDownloadError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
        lockfile_url = None
        worker_lockfile_url = None

    cdn_pure_python_names: list[str] = []
    cdn_extracted_deps: list[tuple[str, pathlib.Path]] = []
    extracted_cdn_cache: dict[str, list[tuple[str, pathlib.Path]]] = {}
    try:
        if not build_config.serve_all_deps:
            cdn_pure_python_names = get_cdn_pure_python_package_names(lockfile)
        elif lockfile is not None:
            for name, entry in lockfile.pure_python_packages.items():
                if entry.in_pyodide_cdn and entry.pyodide_file_name and entry.pyodide_sha256:
                    try:
                        wheel_path = download_pyodide_wheel(
                            entry.pyodide_file_name,
                            lockfile.pyodide_version,
                            entry.pyodide_sha256,
                            modules_dir,
                        )
                    except PyodideDownloadError as e:
                        print(f"Error: {e}", file=sys.stderr)
                        sys.exit(1)
                    if cdn_temp_dir_obj is None:
                        cdn_temp_dir_obj = TemporaryDirectory()
                        cdn_temp_dir_obj.__enter__()
                    extract_dest = pathlib.Path(cdn_temp_dir_obj.name) / _norm_pkg_name(name)
                    extract_dest.mkdir(parents=True, exist_ok=True)
                    extracted = extract_wheel(wheel_path, extract_dest)
                    extracted_cdn_cache[entry.pyodide_file_name] = extracted
                    cdn_extracted_deps.extend(extracted)

        all_bundled_deps = bundled_deps + cdn_extracted_deps

        app_version = generate_app_version(build_config.version)
        wheel_mode = build_config.wheel_mode
        pyodide_package_names = wasm_package_names + cdn_pure_python_names
        use_files_zip = not pyodide_package_names

        main_bundled_norms: set[str] = {
            "webcompy",
            _norm_pkg_name(build_config.app_package_path.name),
            *(_norm_pkg_name(n) for n, _ in all_bundled_deps),
        }
        if lockfile is not None:
            for name, entry in lockfile.pure_python_packages.items():
                if not entry.in_pyodide_cdn or build_config.serve_all_deps:
                    main_bundled_norms.add(_norm_pkg_name(name))

        worker_packages: dict[str, list[str]] = {}
        worker_dep_archives: dict[str, str] = {}

        with TemporaryDirectory() as _temp:
            temp_path = pathlib.Path(_temp)
            if wheel_mode == "split":
                if use_files_zip:
                    fw_wheel = make_browser_webcompy_zip(
                        get_webcompy_packge_dir(),
                        temp_path,
                        app_version,
                    )
                    app_wheel_path = make_webcompy_app_zip(
                        temp_path,
                        get_webcompy_packge_dir(),
                        build_config.app_package_path,
                        app_version,
                        bundled_deps=all_bundled_deps or None,
                        skip_webcompy=True,
                        exclude_rel_prefixes=extra_excluded_prefixes,
                        allow_secret_like_files=allow_secret_like_files,
                    )
                else:
                    fw_wheel = make_browser_webcompy_wheel(
                        get_webcompy_packge_dir(),
                        temp_path,
                        app_version,
                    )
                    app_wheel_path = make_webcompy_app_package(
                        temp_path,
                        get_webcompy_packge_dir(),
                        build_config.app_package_path,
                        app_version,
                        bundled_deps=all_bundled_deps or None,
                        skip_webcompy=True,
                        exclude_rel_prefixes=extra_excluded_prefixes,
                        allow_secret_like_files=allow_secret_like_files,
                    )
                app_wheel_filename = app_wheel_path.name
                fw_wheel_filename = fw_wheel.name
            else:
                if use_files_zip:
                    app_wheel_path = make_webcompy_app_zip(
                        temp_path,
                        get_webcompy_packge_dir(),
                        build_config.app_package_path,
                        app_version,
                        bundled_deps=all_bundled_deps or None,
                        exclude_rel_prefixes=extra_excluded_prefixes,
                        allow_secret_like_files=allow_secret_like_files,
                    )
                else:
                    app_wheel_path = make_webcompy_app_package(
                        temp_path,
                        get_webcompy_packge_dir(),
                        build_config.app_package_path,
                        app_version,
                        bundled_deps=all_bundled_deps or None,
                        exclude_rel_prefixes=extra_excluded_prefixes,
                        allow_secret_like_files=allow_secret_like_files,
                    )
                app_wheel_filename = app_wheel_path.name
                fw_wheel_filename = ""

            import mimetypes

            app_package_files: dict[str, tuple[bytes, str]] = {
                p.name: (
                    p.read_bytes(),
                    mimetypes.guess_type(str(p))[0] or "application/octet-stream",
                )
                for p in sorted(temp_path.iterdir(), key=lambda path: path.name)
                if p.is_file()
            }

            extra_wheel_filenames: list[str] | None = None
            if wheel_mode == "split":
                extra_wheel_filenames = sorted(
                    f.name
                    for f in temp_path.iterdir()
                    if f.is_file() and f.name.endswith((".whl", ".zip")) and f.name != app_wheel_filename
                )

            lockfile_workers = lockfile.workers if lockfile is not None else {}
            all_worker_names = sorted(set(lockfile_workers) | set(worker_layouts))
            if all_worker_names:
                worker_zips_dir = temp_path / "_worker_zips"
                worker_zips_dir.mkdir(exist_ok=True)
                for worker_name in all_worker_names:
                    w_layout = worker_layouts.get(worker_name)
                    excluded_norms = set(main_bundled_norms)
                    if w_layout is not None:
                        excluded_norms.add(_norm_pkg_name(w_layout.pkg_name))

                    w_local_deps: list[tuple[str, pathlib.Path]] = []
                    w_cdn_deps: list[tuple[str, pathlib.Path]] = []
                    if lockfile is not None and worker_name in lockfile_workers:
                        w_wasm = get_worker_wasm_package_names(lockfile, worker_name)
                        w_cdn = (
                            []
                            if build_config.serve_all_deps
                            else get_worker_cdn_pure_python_package_names(lockfile, worker_name)
                        )
                        w_pkgs = w_wasm + w_cdn
                        if w_pkgs:
                            worker_packages[worker_name] = w_pkgs

                        w_local_deps = [
                            (dep_name, dep_dir)
                            for dep_name, dep_dir in get_worker_bundled_deps(
                                lockfile,
                                worker_name,
                                serve_all_deps=build_config.serve_all_deps,
                            )
                            if _norm_pkg_name(dep_name) not in excluded_norms
                        ]
                        if build_config.serve_all_deps:
                            w_entry = lockfile_workers[worker_name]
                            for name, entry in w_entry.pure_python_packages.items():
                                if _norm_pkg_name(name) in excluded_norms:
                                    continue
                                if entry.in_pyodide_cdn and entry.pyodide_file_name and entry.pyodide_sha256:
                                    extracted = extracted_cdn_cache.get(entry.pyodide_file_name)
                                    if extracted is None:
                                        try:
                                            wheel_path = download_pyodide_wheel(
                                                entry.pyodide_file_name,
                                                lockfile.pyodide_version,
                                                entry.pyodide_sha256,
                                                modules_dir,
                                            )
                                        except PyodideDownloadError as e:
                                            print(f"Error: {e}", file=sys.stderr)
                                            sys.exit(1)
                                        if cdn_temp_dir_obj is None:
                                            cdn_temp_dir_obj = TemporaryDirectory()
                                            cdn_temp_dir_obj.__enter__()
                                        extract_dest = pathlib.Path(cdn_temp_dir_obj.name) / _norm_pkg_name(name)
                                        extract_dest.mkdir(parents=True, exist_ok=True)
                                        extracted = extract_wheel(wheel_path, extract_dest)
                                        extracted_cdn_cache[entry.pyodide_file_name] = extracted
                                    w_cdn_deps.extend(
                                        (ext_name, ext_dir)
                                        for ext_name, ext_dir in extracted
                                        if _norm_pkg_name(ext_name) not in excluded_norms
                                    )

                    ext_pkg_entry = [(w_layout.pkg_name, w_layout.pkg_dir)] if w_layout is not None else []
                    combined_worker_deps = ext_pkg_entry + w_local_deps + w_cdn_deps
                    if combined_worker_deps:
                        w_zip_path = make_worker_deps_zip(
                            worker_zips_dir,
                            _worker_slug(worker_name),
                            combined_worker_deps,
                            allow_secret_like_files=allow_secret_like_files,
                        )
                        if w_zip_path is not None:
                            w_bytes = w_zip_path.read_bytes()
                            if (
                                w_zip_path.name in app_package_files
                                and app_package_files[w_zip_path.name][0] != w_bytes
                            ):
                                raise WebComPyCliException(
                                    f"Worker dependency archive filename collision {w_zip_path.name!r} for {worker_name!r}."
                                )
                            app_package_files[w_zip_path.name] = (
                                w_bytes,
                                mimetypes.guess_type(str(w_zip_path))[0] or "application/zip",
                            )
                            worker_dep_archives[worker_name] = w_zip_path.name

                app_package_files = dict(sorted(app_package_files.items()))

            worker_fw_archives: dict[str, str] = {}
            worker_registry_fw = getattr(app, "_worker_registry", None)
            if (
                wheel_mode == "split"
                and use_files_zip
                and not build_config.single_file
                and worker_registry_fw is not None
                and len(worker_registry_fw) > 0
            ):
                from webcompy_cli._dependency_resolver import worker_imports_webcompy_ui_or_flow
                from webcompy_cli._workers import _parse_entrypoint

                app_parent_root = build_config.app_package_path.parent.resolve()
                static_dir_for_workers = (build_config.app_package_path / build_config.static_files_dir).resolve()
                pruned_fw_name: str | None = None
                for worker in sorted(worker_registry_fw, key=lambda w: w.name):
                    if worker.name == EXECUTOR_WORKER_NAME:
                        continue
                    source_path: pathlib.Path | None = None
                    search_roots: tuple[pathlib.Path, ...] = ()
                    raw_script = (worker.script or "").strip()
                    raw_entrypoint = (worker.entrypoint or "").strip()
                    if raw_script:
                        if not raw_script.startswith(("http://", "https://", "data:")):
                            rel_script = raw_script.lstrip("/")
                            for base_dir in (static_dir_for_workers, build_config.app_package_path.resolve()):
                                cand = (base_dir / rel_script).resolve()
                                try:
                                    cand.relative_to(base_dir)
                                except ValueError:
                                    continue
                                if cand.is_file():
                                    source_path = cand
                                    search_roots = (base_dir, app_parent_root)
                                    break
                    elif raw_entrypoint:
                        try:
                            mod_name, _attr = _parse_entrypoint(raw_entrypoint)
                        except Exception:
                            mod_name = ""
                        if mod_name:
                            parts = mod_name.split(".")
                            w_layout = worker_layouts.get(worker.name)
                            if w_layout is not None and parts[0] == w_layout.pkg_name:
                                rel_base = w_layout.pkg_dir.joinpath(*parts[1:]) if len(parts) > 1 else w_layout.pkg_dir
                                if len(parts) == 1:
                                    cand = w_layout.pkg_dir / "__init__.py"
                                    source_path = cand if cand.is_file() else None
                                elif rel_base.with_suffix(".py").is_file():
                                    source_path = rel_base.with_suffix(".py")
                                elif (rel_base / "__init__.py").is_file():
                                    source_path = rel_base / "__init__.py"
                                search_roots = (w_layout.pkg_dir.parent, app_parent_root)
                            elif parts[0] == build_config.app_package_path.name:
                                rel_base = (
                                    build_config.app_package_path.joinpath(*parts[1:])
                                    if len(parts) > 1
                                    else build_config.app_package_path
                                )
                                if len(parts) == 1:
                                    cand = build_config.app_package_path / "__init__.py"
                                    source_path = cand if cand.is_file() else None
                                elif rel_base.with_suffix(".py").is_file():
                                    source_path = rel_base.with_suffix(".py")
                                elif (rel_base / "__init__.py").is_file():
                                    source_path = rel_base / "__init__.py"
                                search_roots = (build_config.app_package_path.parent,)

                    if source_path is None or worker_imports_webcompy_ui_or_flow(
                        source_path, search_roots=search_roots
                    ):
                        continue

                    if pruned_fw_name is None:
                        worker_zips_dir = temp_path / "_worker_zips"
                        worker_zips_dir.mkdir(exist_ok=True)
                        pruned_fw_path = make_worker_webcompy_zip(
                            get_webcompy_packge_dir(),
                            worker_zips_dir,
                            include_ui=False,
                        )
                        pruned_fw_bytes = pruned_fw_path.read_bytes()
                        if (
                            pruned_fw_path.name in app_package_files
                            and app_package_files[pruned_fw_path.name][0] != pruned_fw_bytes
                        ):
                            raise WebComPyCliException(
                                f"Worker framework archive filename collision {pruned_fw_path.name!r}."
                            )
                        app_package_files[pruned_fw_path.name] = (
                            pruned_fw_bytes,
                            mimetypes.guess_type(str(pruned_fw_path))[0] or "application/zip",
                        )
                        pruned_fw_name = pruned_fw_path.name
                    worker_fw_archives[worker.name] = pruned_fw_name

                if worker_fw_archives:
                    app_package_files = dict(sorted(app_package_files.items()))
    finally:
        if cdn_temp_dir_obj is not None:
            cdn_temp_dir_obj.cleanup()
            cdn_temp_dir_obj = None

    if not dev_mode:
        from webcompy_cli._secret_guard import adapt_allow_patterns_for_subdir

        static_files_dir = (build_config.app_package_path / build_config.static_files_dir).absolute()
        static_allow = adapt_allow_patterns_for_subdir(
            allow_secret_like_files,
            build_config.app_package_path,
            static_files_dir,
        )
        asset_hashes, framework_ui_index_css = _compute_asset_hashes(
            static_files_dir,
            allow_secret_like_files=static_allow,
        )
        resource_version = _compute_resource_version(build_config.app_package_path, resource_allow_list)
    else:
        asset_hashes = None
        framework_ui_index_css = None
        resource_version = None

    worker_package_dirs = (
        {name: (layout.pkg_name, layout.pkg_dir) for name, layout in worker_layouts.items()} if worker_layouts else None
    )
    worker_uses_files_zip = app_wheel_filename.endswith(".zip") and not pyodide_package_names
    worker_script_files, worker_script_map = resolve_worker_scripts(
        app,
        app_package_path=build_config.app_package_path,
        use_files_zip=worker_uses_files_zip,
        extra_wheel_filenames=extra_wheel_filenames,
        worker_dep_archives=worker_dep_archives or None,
        worker_package_dirs=worker_package_dirs,
    )

    return BuildArtifacts(
        app_version=app_version,
        wheel_filename=app_wheel_filename,
        fw_wheel_filename=fw_wheel_filename,
        extra_wheel_filenames=extra_wheel_filenames,
        pyodide_package_names=pyodide_package_names,
        wasm_local_urls=wasm_local_urls or None,
        lockfile_url=lockfile_url,
        runtime_serving=resolved_runtime_serving,
        app_package_files=app_package_files,
        wasm_asset_files=wasm_asset_files or None,
        runtime_asset_files=runtime_asset_files or None,
        resource_allow_list=resource_allow_list,
        resource_version=resource_version,
        asset_hashes=asset_hashes,
        framework_ui_index_css=framework_ui_index_css,
        worker_script_files=worker_script_files,
        worker_script_map=worker_script_map,
        worker_packages=worker_packages or None,
        worker_dep_archives=worker_dep_archives or None,
        worker_fw_archives=worker_fw_archives or None,
        worker_lockfile_url=worker_lockfile_url,
        dist_dir=dist_dir,
        dev_mode=dev_mode,
        cdn_temp_dir_obj=cdn_temp_dir_obj,
    )
