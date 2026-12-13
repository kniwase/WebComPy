"""Lock file schema and helpers for reproducible browser dependencies."""

from __future__ import annotations

import json
import pathlib
from collections.abc import Mapping
from dataclasses import dataclass, field

from webcompy_cli._pyodide_lock import (
    PyodideLockFetchError,
    fetch_pyodide_lock,
    get_pyodide_version,
)

LOCKFILE_VERSION = 2
LOCKFILE_NAME = "webcompy-lock.json"


def _norm_pkg_name(name: str) -> str:
    return name.lower().replace("-", "_").replace(".", "_")


@dataclass
class WasmPackageEntry:
    version: str
    file_name: str
    sha256: str | None = None
    source: str = "explicit"

    def to_dict(self) -> dict:
        d: dict = {
            "version": self.version,
            "file_name": self.file_name,
            "source": self.source,
        }
        if self.sha256 is not None:
            d["sha256"] = self.sha256
        return d

    @classmethod
    def from_dict(cls, data: dict) -> WasmPackageEntry:
        return cls(
            version=data["version"],
            file_name=data["file_name"],
            sha256=data.get("sha256"),
            source=data.get("source", "explicit"),
        )


@dataclass
class PurePythonPackageEntry:
    version: str
    source: str
    in_pyodide_cdn: bool
    pyodide_file_name: str | None = None
    pyodide_sha256: str | None = None

    def to_dict(self) -> dict:
        d: dict = {
            "version": self.version,
            "source": self.source,
            "in_pyodide_cdn": self.in_pyodide_cdn,
        }
        if self.in_pyodide_cdn and self.pyodide_file_name is not None:
            d["pyodide_file_name"] = self.pyodide_file_name
        if self.in_pyodide_cdn and self.pyodide_sha256 is not None:
            d["pyodide_sha256"] = self.pyodide_sha256
        return d

    @classmethod
    def from_dict(cls, data: dict) -> PurePythonPackageEntry:
        return cls(
            version=data["version"],
            source=data["source"],
            in_pyodide_cdn=data["in_pyodide_cdn"],
            pyodide_file_name=data.get("pyodide_file_name"),
            pyodide_sha256=data.get("pyodide_sha256"),
        )


@dataclass
class WorkerLockEntry:
    wasm_packages: dict[str, WasmPackageEntry] = field(default_factory=dict)
    pure_python_packages: dict[str, PurePythonPackageEntry] = field(default_factory=dict)

    def is_empty(self) -> bool:
        return not self.wasm_packages and not self.pure_python_packages

    def to_dict(self) -> dict:
        return {
            "wasm_packages": {name: entry.to_dict() for name, entry in self.wasm_packages.items()},
            "pure_python_packages": {name: entry.to_dict() for name, entry in self.pure_python_packages.items()},
        }

    @classmethod
    def from_dict(cls, data: dict) -> WorkerLockEntry:
        wasm_raw = data.get("wasm_packages", {})
        pp_raw = data.get("pure_python_packages", {})
        if not isinstance(wasm_raw, dict) or not isinstance(pp_raw, dict):
            raise TypeError("Worker lock entry fields must be objects")
        wasm_packages = {name: WasmPackageEntry.from_dict(entry) for name, entry in wasm_raw.items()}
        pure_python_packages = {name: PurePythonPackageEntry.from_dict(entry) for name, entry in pp_raw.items()}
        return cls(wasm_packages=wasm_packages, pure_python_packages=pure_python_packages)


@dataclass
class RuntimeAssetEntry:
    url: str
    sha256: str | None = None

    def to_dict(self) -> dict:
        return {"url": self.url, "sha256": self.sha256}

    @classmethod
    def from_dict(cls, data: dict) -> RuntimeAssetEntry:
        return cls(
            url=data["url"],
            sha256=data.get("sha256"),
        )


@dataclass
class Lockfile:
    pyodide_version: str
    pyscript_version: str
    wasm_packages: dict[str, WasmPackageEntry] = field(default_factory=dict)
    pure_python_packages: dict[str, PurePythonPackageEntry] = field(default_factory=dict)
    wasm_serving: str = "cdn"
    runtime_serving: str = "cdn"
    runtime_assets: dict[str, RuntimeAssetEntry] = field(default_factory=dict)
    standalone: bool = False
    workers: dict[str, WorkerLockEntry] = field(default_factory=dict)

    def to_dict(self) -> dict:
        d: dict = {
            "version": LOCKFILE_VERSION,
            "pyodide_version": self.pyodide_version,
            "pyscript_version": self.pyscript_version,
            "wasm_serving": self.wasm_serving,
            "runtime_serving": self.runtime_serving,
            "standalone": self.standalone,
            "wasm_packages": {name: entry.to_dict() for name, entry in self.wasm_packages.items()},
            "pure_python_packages": {name: entry.to_dict() for name, entry in self.pure_python_packages.items()},
        }
        if self.runtime_serving == "local":
            d["runtime_assets"] = {name: entry.to_dict() for name, entry in self.runtime_assets.items()}
        non_empty_workers = {
            name: entry.to_dict() for name, entry in sorted(self.workers.items()) if not entry.is_empty()
        }
        if non_empty_workers:
            d["workers"] = non_empty_workers
        return d


def load_lockfile(path: pathlib.Path) -> Lockfile | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not isinstance(data, dict) or data.get("version") != LOCKFILE_VERSION:
        return None
    try:
        wasm_packages = {
            name: WasmPackageEntry.from_dict(entry) for name, entry in data.get("wasm_packages", {}).items()
        }
        pure_python_packages = {
            name: PurePythonPackageEntry.from_dict(entry)
            for name, entry in data.get("pure_python_packages", {}).items()
        }
        runtime_assets_data = data.get("runtime_assets") or data.get("standalone_assets")
        runtime_assets: dict[str, RuntimeAssetEntry] = {}
        if runtime_assets_data:
            runtime_assets = {name: RuntimeAssetEntry.from_dict(entry) for name, entry in runtime_assets_data.items()}
        workers: dict[str, WorkerLockEntry] = {}
        raw_workers = data.get("workers")
        if raw_workers is not None:
            if not isinstance(raw_workers, dict):
                return None
            for worker_name, worker_data in raw_workers.items():
                if not isinstance(worker_name, str) or not worker_name.strip() or not isinstance(worker_data, dict):
                    return None
                workers[worker_name] = WorkerLockEntry.from_dict(worker_data)
        return Lockfile(
            pyodide_version=data["pyodide_version"],
            pyscript_version=data["pyscript_version"],
            wasm_packages=wasm_packages,
            pure_python_packages=pure_python_packages,
            wasm_serving=data.get("wasm_serving", "cdn"),
            runtime_serving=data.get("runtime_serving", "cdn"),
            runtime_assets=runtime_assets,
            standalone=data.get("standalone", False),
            workers=workers,
        )
    except (KeyError, TypeError, AttributeError):
        return None


def save_lockfile(lockfile: Lockfile, path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(lockfile.to_dict(), indent=2) + "\n",
        encoding="utf-8",
    )


def _classified_to_package_entries(
    classified: list,
    pyodide_lock: dict,
) -> tuple[dict[str, WasmPackageEntry], dict[str, PurePythonPackageEntry]]:
    from webcompy_cli._dependency_resolver import PackageKind

    wasm_packages: dict[str, WasmPackageEntry] = {}
    pure_python_packages: dict[str, PurePythonPackageEntry] = {}

    for dep in classified:
        lock_source = dep.source
        if dep.kind == PackageKind.WASM:
            pkg_info = pyodide_lock.get("packages", {}).get(dep.name, {})
            file_name = pkg_info.get("file_name", "")
            sha256 = dep.pyodide_sha256
            wasm_packages[dep.name] = WasmPackageEntry(
                version=dep.version,
                file_name=file_name,
                sha256=sha256,
                source=lock_source,
            )
        elif dep.kind in (PackageKind.CDN_PURE_PYTHON, PackageKind.LOCAL_PURE_PYTHON):
            is_cdn = dep.kind == PackageKind.CDN_PURE_PYTHON
            pure_python_packages[dep.name] = PurePythonPackageEntry(
                version=dep.version,
                source=lock_source,
                in_pyodide_cdn=is_cdn,
                pyodide_file_name=dep.pyodide_file_name if is_cdn else None,
                pyodide_sha256=dep.pyodide_sha256 if is_cdn else None,
            )

    return wasm_packages, pure_python_packages


def generate_lockfile(
    dependencies: list[str],
    pyscript_version: str,
    modules_dir: pathlib.Path,
    pyodide_version: str | None = None,
    wasm_serving: str = "cdn",
    runtime_serving: str = "cdn",
    standalone: bool = False,
    worker_dependencies: Mapping[str, list[str]] | None = None,
    *,
    include_micropython: bool = False,
) -> tuple[Lockfile, list[str], list[str]]:
    if pyodide_version is None:
        pyodide_version = get_pyodide_version(pyscript_version)

    pyodide_lock = fetch_pyodide_lock(pyodide_version, modules_dir)

    from webcompy_cli._dependency_resolver import classify_dependencies, classify_worker_dependencies

    classified, errors, warnings = classify_dependencies(dependencies, pyodide_lock)
    wasm_packages, pure_python_packages = _classified_to_package_entries(classified, pyodide_lock)

    workers: dict[str, WorkerLockEntry] = {}
    if worker_dependencies:
        worker_classified, worker_errors, worker_warnings = classify_worker_dependencies(
            worker_dependencies,
            pyodide_lock,
        )
        errors.extend(worker_errors)
        warnings.extend(worker_warnings)
        for worker_name in sorted(worker_classified):
            w_wasm, w_pp = _classified_to_package_entries(worker_classified[worker_name], pyodide_lock)
            entry = WorkerLockEntry(wasm_packages=w_wasm, pure_python_packages=w_pp)
            if not entry.is_empty():
                workers[worker_name] = entry

    runtime_assets: dict[str, RuntimeAssetEntry] = {}
    if runtime_serving == "local":
        from webcompy_cli._pyodide_lock import PYODIDE_RUNTIME_URL_TEMPLATE
        from webcompy_cli._runtime_downloader import (
            MICROPYTHON_RUNTIME_ASSETS,
            PYSCRIPT_OFFLINE_URL_TEMPLATE,
            get_pyodide_runtime_assets,
        )

        offline_url = PYSCRIPT_OFFLINE_URL_TEMPLATE.format(pyscript_version=pyscript_version)
        for asset_key in ("core.js", "core.css"):
            runtime_assets[asset_key] = RuntimeAssetEntry(url=offline_url)
        if include_micropython:
            for mpy_rel in MICROPYTHON_RUNTIME_ASSETS:
                mpy_key = mpy_rel.rsplit("/", 1)[-1]
                runtime_assets[mpy_key] = RuntimeAssetEntry(url=offline_url)
        for asset_key in get_pyodide_runtime_assets(pyodide_version):
            url = PYODIDE_RUNTIME_URL_TEMPLATE.format(pyodide_version=pyodide_version, filename=asset_key)
            runtime_assets[asset_key] = RuntimeAssetEntry(url=url)

    lockfile = Lockfile(
        pyodide_version=pyodide_version,
        pyscript_version=pyscript_version,
        wasm_packages=wasm_packages,
        pure_python_packages=pure_python_packages,
        wasm_serving=wasm_serving,
        runtime_serving=runtime_serving,
        runtime_assets=runtime_assets,
        standalone=standalone,
        workers=workers,
    )

    return lockfile, errors, warnings


def validate_lockfile(
    lockfile: Lockfile,
    dependencies: list[str],
    worker_dependencies: Mapping[str, list[str]] | None = None,
) -> list[str]:
    issues: list[str] = []
    explicit_pp = {name for name, entry in lockfile.pure_python_packages.items() if entry.source == "explicit"}
    explicit_wasm = {name for name, entry in lockfile.wasm_packages.items() if entry.source == "explicit"}
    all_explicit_in_lock = explicit_pp | explicit_wasm
    dep_set = {_norm_pkg_name(d) for d in dependencies}
    lock_set = {_norm_pkg_name(n) for n in all_explicit_in_lock}
    missing = dep_set - lock_set
    if missing:
        issues.append(f"Dependencies missing from lock file: {', '.join(sorted(missing))}")
    extra = lock_set - dep_set
    if extra:
        issues.append(f"Stale explicit dependencies in lock file: {', '.join(sorted(extra))}")

    active_worker_deps = {name: deps for name, deps in (worker_dependencies or {}).items() if deps}
    locked_worker_names = {name for name, entry in lockfile.workers.items() if not entry.is_empty()}
    expected_worker_names = set(active_worker_deps.keys())

    missing_workers = expected_worker_names - locked_worker_names
    if missing_workers:
        issues.append(f"Workers missing from lock file: {', '.join(sorted(missing_workers))}")
    extra_workers = locked_worker_names - expected_worker_names
    if extra_workers:
        issues.append(f"Stale workers in lock file: {', '.join(sorted(extra_workers))}")

    for worker_name in sorted(expected_worker_names & locked_worker_names):
        w_entry = lockfile.workers[worker_name]
        w_explicit_pp = {name for name, e in w_entry.pure_python_packages.items() if e.source == "explicit"}
        w_explicit_wasm = {name for name, e in w_entry.wasm_packages.items() if e.source == "explicit"}
        w_lock_set = {_norm_pkg_name(n) for n in (w_explicit_pp | w_explicit_wasm)}
        w_dep_set = {_norm_pkg_name(d) for d in active_worker_deps[worker_name]}
        w_missing = w_dep_set - w_lock_set
        if w_missing:
            issues.append(
                f"Dependencies missing from worker {worker_name!r} lock entry: {', '.join(sorted(w_missing))}"
            )
        w_extra = w_lock_set - w_dep_set
        if w_extra:
            issues.append(
                f"Stale explicit dependencies in worker {worker_name!r} lock entry: {', '.join(sorted(w_extra))}"
            )

    return issues


def validate_local_environment(
    lockfile: Lockfile,
    serve_all_deps: bool = True,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    from webcompy_cli._dependency_resolver import _find_package_dir, _get_package_version

    for name, entry in lockfile.pure_python_packages.items():
        if entry.in_pyodide_cdn:
            local_version = _get_package_version(name)
            if local_version is not None and local_version != entry.version:
                warnings.append(
                    f"Package '{name}' version mismatch: lock file has {entry.version}, "
                    f"local has {local_version}. "
                    f"The local version will be used for SSR/SSG, "
                    f"while the CDN version will be used in the browser."
                )
            elif local_version is None:
                warnings.append(
                    f"Package '{name}' (version {entry.version}) is available in the Pyodide CDN "
                    f"and will be {'downloaded and bundled' if serve_all_deps else 'loaded from CDN'}. "
                    f"It is not installed locally, which may affect SSR/SSG."
                )
        else:
            pkg_dir = _find_package_dir(name)
            if pkg_dir is None:
                errors.append(
                    f"Package '{name}' (version {entry.version}) listed in lock file "
                    f"is not installed locally. Install it with: pip install {name}=={entry.version}"
                )
                continue
            local_version = _get_package_version(name)
            if local_version is None or local_version != entry.version:
                if local_version is None:
                    errors.append(
                        f"Package '{name}' version could not be determined locally, "
                        f"but lock file requires {entry.version}. "
                        f"Ensure the package is properly installed with: pip install {name}=={entry.version}"
                    )
                else:
                    errors.append(
                        f"Package '{name}' version mismatch: lock file has {entry.version}, "
                        f"local has {local_version}. "
                        f"Install the correct version with: pip install {name}=={entry.version}"
                    )

    main_pp_norms = {_norm_pkg_name(n) for n in lockfile.pure_python_packages}
    seen_worker_pp: set[str] = set()
    for worker_name in sorted(lockfile.workers):
        worker_entry = lockfile.workers[worker_name]
        for name, entry in worker_entry.pure_python_packages.items():
            norm = _norm_pkg_name(name)
            if norm in main_pp_norms or norm in seen_worker_pp:
                continue
            seen_worker_pp.add(norm)
            if entry.in_pyodide_cdn:
                local_version = _get_package_version(name)
                if local_version is not None and local_version != entry.version:
                    warnings.append(
                        f"[worker '{worker_name}'] Package '{name}' version mismatch: lock file has {entry.version}, "
                        f"local has {local_version}. "
                        f"InProcessWorkerPort tests will use the local version while browser workers use CDN/bundled."
                    )
                elif local_version is None:
                    warnings.append(
                        f"[worker '{worker_name}'] Package '{name}' (version {entry.version}) is available in the Pyodide CDN "
                        f"and will be {'downloaded and bundled' if serve_all_deps else 'loaded from CDN'}. "
                        f"It is not installed locally (SSR workers are no-ops, while InProcessWorkerPort tests require local installation)."
                    )
            else:
                pkg_dir = _find_package_dir(name)
                if pkg_dir is None:
                    errors.append(
                        f"[worker '{worker_name}'] Package '{name}' (version {entry.version}) listed in lock file "
                        f"is not installed locally. Install it with: pip install {name}=={entry.version}"
                    )
                    continue
                local_version = _get_package_version(name)
                if local_version is None or local_version != entry.version:
                    if local_version is None:
                        errors.append(
                            f"[worker '{worker_name}'] Package '{name}' version could not be determined locally, "
                            f"but lock file requires {entry.version}. "
                            f"Ensure the package is properly installed with: pip install {name}=={entry.version}"
                        )
                    else:
                        errors.append(
                            f"[worker '{worker_name}'] Package '{name}' version mismatch: lock file has {entry.version}, "
                            f"local has {local_version}. "
                            f"Install the correct version with: pip install {name}=={entry.version}"
                        )

    return errors, warnings


def _collect_local_pure_python_dirs(
    pure_python_packages: Mapping[str, PurePythonPackageEntry],
) -> list[tuple[str, pathlib.Path]]:
    from webcompy_cli._dependency_resolver import _find_package_dir

    result: list[tuple[str, pathlib.Path]] = []
    seen: set[str] = set()
    for name, entry in pure_python_packages.items():
        if entry.in_pyodide_cdn:
            continue
        norm = _norm_pkg_name(name)
        if norm in seen:
            continue
        seen.add(norm)
        pkg_dir = _find_package_dir(name)
        if pkg_dir is not None:
            result.append((name, pkg_dir))
    return result


def get_bundled_deps(
    lockfile: Lockfile | None,
    serve_all_deps: bool = True,
) -> list[tuple[str, pathlib.Path]]:
    if lockfile is None:
        return []
    return _collect_local_pure_python_dirs(lockfile.pure_python_packages)


def get_worker_bundled_deps(
    lockfile: Lockfile | None,
    worker_name: str,
    serve_all_deps: bool = True,
) -> list[tuple[str, pathlib.Path]]:
    if lockfile is None:
        return []
    worker_entry = lockfile.workers.get(worker_name)
    if worker_entry is None:
        return []
    return _collect_local_pure_python_dirs(worker_entry.pure_python_packages)


def get_wasm_package_names(
    lockfile: Lockfile | None,
) -> list[str]:
    if lockfile is None:
        return []
    return list(lockfile.wasm_packages.keys())


def get_worker_wasm_package_names(
    lockfile: Lockfile | None,
    worker_name: str,
) -> list[str]:
    if lockfile is None:
        return []
    worker_entry = lockfile.workers.get(worker_name)
    if worker_entry is None:
        return []
    return list(worker_entry.wasm_packages.keys())


def get_all_wasm_packages(
    lockfile: Lockfile | None,
) -> dict[str, WasmPackageEntry]:
    if lockfile is None:
        return {}
    merged: dict[str, WasmPackageEntry] = dict(lockfile.wasm_packages)
    for worker_name in sorted(lockfile.workers):
        for name, entry in lockfile.workers[worker_name].wasm_packages.items():
            if name not in merged:
                merged[name] = entry
    return merged


def get_cdn_pure_python_package_names(
    lockfile: Lockfile | None,
) -> list[str]:
    if lockfile is None:
        return []
    return [name for name, entry in lockfile.pure_python_packages.items() if entry.in_pyodide_cdn]


def get_worker_cdn_pure_python_package_names(
    lockfile: Lockfile | None,
    worker_name: str,
) -> list[str]:
    if lockfile is None:
        return []
    worker_entry = lockfile.workers.get(worker_name)
    if worker_entry is None:
        return []
    return [name for name, entry in worker_entry.pure_python_packages.items() if entry.in_pyodide_cdn]


def verify_and_update_runtime_assets(
    runtime_asset_results: dict[str, tuple[pathlib.Path, str]],
    lockfile: Lockfile,
    pyscript_version: str,
    lockfile_path: pathlib.Path,
) -> None:
    from webcompy_cli._pyodide_lock import PYODIDE_RUNTIME_URL_TEMPLATE
    from webcompy_cli._runtime_downloader import PYSCRIPT_OFFLINE_URL_TEMPLATE, RuntimeDownloadError

    expected_hashes: dict[str, str] = {}
    if lockfile.runtime_assets:
        for asset_key, entry in lockfile.runtime_assets.items():
            if entry.sha256 is not None:
                expected_hashes[asset_key] = entry.sha256
    for rel_path, (_asset_path, computed_sha256) in runtime_asset_results.items():
        filename = rel_path.rsplit("/", 1)[-1]
        if filename in expected_hashes and computed_sha256 != expected_hashes[filename]:
            raise RuntimeDownloadError(
                f"SHA256 mismatch for runtime asset {filename}. "
                f"Expected: {expected_hashes[filename]}, got: {computed_sha256}."
            )
    lockfile.runtime_assets = {}
    for rel_path, (_asset_path, computed_sha256) in runtime_asset_results.items():
        filename = rel_path.rsplit("/", 1)[-1]
        if rel_path.startswith("pyodide/"):
            url = PYODIDE_RUNTIME_URL_TEMPLATE.format(pyodide_version=lockfile.pyodide_version, filename=filename)
        else:
            url = PYSCRIPT_OFFLINE_URL_TEMPLATE.format(pyscript_version=pyscript_version)
        lockfile.runtime_assets[filename] = RuntimeAssetEntry(url=url, sha256=computed_sha256)
    save_lockfile(lockfile, lockfile_path)


def resolve_lockfile(
    dependencies: list[str],
    pyscript_version: str,
    lockfile_path: pathlib.Path,
    modules_dir: pathlib.Path,
    wasm_serving: str = "cdn",
    runtime_serving: str = "cdn",
    standalone: bool = False,
    worker_dependencies: Mapping[str, list[str]] | None = None,
    *,
    include_micropython: bool = False,
) -> tuple[Lockfile | None, list[str], list[str]]:
    existing = load_lockfile(lockfile_path)
    if existing is not None:
        expected_pyodide_version = get_pyodide_version(pyscript_version)
        version_matches = (
            existing.pyscript_version == pyscript_version and existing.pyodide_version == expected_pyodide_version
        )
        issues = validate_lockfile(existing, dependencies, worker_dependencies=worker_dependencies)
        if version_matches and not issues:
            if runtime_serving == "local" and include_micropython:
                from webcompy_cli._runtime_downloader import MICROPYTHON_RUNTIME_ASSETS, PYSCRIPT_OFFLINE_URL_TEMPLATE

                offline_url = PYSCRIPT_OFFLINE_URL_TEMPLATE.format(pyscript_version=pyscript_version)
                updated = False
                for mpy_rel in MICROPYTHON_RUNTIME_ASSETS:
                    mpy_key = mpy_rel.rsplit("/", 1)[-1]
                    if mpy_key not in existing.runtime_assets:
                        existing.runtime_assets[mpy_key] = RuntimeAssetEntry(url=offline_url)
                        updated = True
                if updated:
                    save_lockfile(existing, lockfile_path)
            return existing, [], []
    try:
        lockfile, errors, warnings = generate_lockfile(
            dependencies,
            pyscript_version,
            modules_dir,
            wasm_serving=wasm_serving,
            runtime_serving=runtime_serving,
            standalone=standalone,
            worker_dependencies=worker_dependencies,
            include_micropython=include_micropython,
        )
    except PyodideLockFetchError as e:
        if existing is not None:
            return existing, [str(e)], []
        return None, [str(e)], []
    save_lockfile(lockfile, lockfile_path)
    return lockfile, errors, warnings
