"""Classification of application dependencies for browser deployment."""

from __future__ import annotations

import ast
import importlib.metadata
import importlib.util
import pathlib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Literal


class PackageKind(Enum):
    WASM = "wasm"
    CDN_PURE_PYTHON = "cdn_pure_python"
    LOCAL_PURE_PYTHON = "local_pure_python"


@dataclass
class ClassifiedDependency:
    name: str
    version: str
    source: Literal["explicit", "transitive"]
    kind: PackageKind
    pyodide_file_name: str | None = None
    pyodide_sha256: str | None = None
    pkg_dir: pathlib.Path | None = None


def _is_pure_python_package(pkg_dir: pathlib.Path) -> bool:
    if pkg_dir.is_file():
        return not pkg_dir.name.endswith((".so", ".pyd", ".dylib"))
    for _root, _dirs, files in pkg_dir.walk():
        for f in files:
            if f.endswith((".so", ".pyd", ".dylib")):
                return False
    return True


def _classify_from_pyodide_lock(pkg_name: str, pyodide_lock: dict) -> PackageKind | None:
    packages = pyodide_lock.get("packages", {})
    pkg_info = packages.get(pkg_name)
    if pkg_info is None:
        return None
    file_name = pkg_info.get("file_name", "")
    if "wasm32" in file_name:
        return PackageKind.WASM
    return PackageKind.CDN_PURE_PYTHON


def _find_package_dir(package_name: str) -> pathlib.Path | None:
    normalized = package_name.replace("-", "_").replace(".", "_")
    spec = importlib.util.find_spec(normalized)
    if spec is None:
        spec = importlib.util.find_spec(package_name)
    if spec is None:
        return None
    if spec.origin is None:
        if spec.submodule_search_locations:
            for loc in spec.submodule_search_locations:
                p = pathlib.Path(loc)
                if p.is_dir():
                    return p
        return None
    origin = pathlib.Path(spec.origin)
    if origin.is_file() and origin.name == "__init__.py":
        return origin.parent
    if origin.is_file():
        return origin
    return None


def _get_package_version(package_name: str) -> str | None:
    normalized = package_name.replace("-", "_")
    try:
        return importlib.metadata.version(normalized)
    except importlib.metadata.PackageNotFoundError:
        pass
    try:
        return importlib.metadata.version(package_name)
    except importlib.metadata.PackageNotFoundError:
        return None


def _resolve_transitive_deps_via_pyodide_lock(
    package_name: str,
    pyodide_lock: dict,
    visited: set[str] | None = None,
) -> set[str]:
    if visited is None:
        visited = set()
    if package_name in visited:
        return set()
    visited.add(package_name)
    packages = pyodide_lock.get("packages", {})
    pkg_info = packages.get(package_name)
    if pkg_info is None:
        return set()
    result: set[str] = set()
    for dep in pkg_info.get("depends", []):
        dep_name = dep.split("[")[0].split(";")[0].strip()
        if dep_name and dep_name in packages:
            result.add(dep_name)
            result |= _resolve_transitive_deps_via_pyodide_lock(dep_name, pyodide_lock, visited)
    return result


def _get_pyodide_sha256(pkg_name: str, pyodide_lock: dict) -> str | None:
    packages = pyodide_lock.get("packages", {})
    pkg_info = packages.get(pkg_name)
    if pkg_info is None:
        return None
    return pkg_info.get("sha256")


def _resolve_transitive_deps_local(package_name: str) -> set[str]:
    try:
        reqs = importlib.metadata.requires(package_name)
    except importlib.metadata.PackageNotFoundError:
        try:
            reqs = importlib.metadata.requires(package_name.replace("-", "_"))
        except importlib.metadata.PackageNotFoundError:
            return set()
    if reqs is None:
        return set()
    result: set[str] = set()
    for req_str in reqs:
        dep_part = req_str.split(";")[0].strip()
        marker_part = req_str.split(";")[1].strip() if ";" in req_str else ""
        if marker_part:
            try:
                from packaging.markers import Marker

                if not Marker(marker_part).evaluate():
                    continue
            except Exception:
                continue
        dep_name = dep_part.split(">")[0].split("<")[0].split("=")[0].split("!")[0].split("~")[0].strip()
        dep_name = dep_name.split("[")[0].strip()
        if dep_name and dep_name[0].isalpha():
            result.add(dep_name)
    return result


_SERVER_ONLY_WORKSPACE_PACKAGES: frozenset[str] = frozenset(
    {
        "webcompy_server",
        "webcompy_cli",
        "webcompy_testing",
    }
)


_PEP508_SPLIT_RE = re.compile(r"[\s\[<>=!~;@]")


def _normalize_workspace_name(name: str) -> str:
    base = _PEP508_SPLIT_RE.split(name.strip(), maxsplit=1)[0]
    return base.lower().replace("-", "_").replace(".", "_")


def _server_only_error(dep_name: str, config_hint: str) -> str:
    dist_name = _normalize_workspace_name(dep_name).replace("_", "-")
    return (
        f"Package '{dep_name}' ({dist_name}) is a server-only CPython package and cannot be bundled "
        f"into browser or Web Worker environments ({config_hint}). "
        "Use 'webcompy.data' in browser/worker imports instead."
    )


def _is_ui_guard_exempt(test: ast.expr) -> bool:
    if isinstance(test, ast.Name) and test.id == "TYPE_CHECKING":
        return True
    if isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING":
        return True
    return isinstance(test, ast.Constant) and test.value is False


def _is_inside_roots(path: pathlib.Path, roots: tuple[pathlib.Path, ...]) -> bool:
    resolved = path.resolve()
    for root in roots:
        try:
            resolved.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def _resolve_module_candidates(
    base_dir: pathlib.Path,
    parts: list[str],
    roots: tuple[pathlib.Path, ...],
) -> list[pathlib.Path]:
    found: list[pathlib.Path] = []
    if not parts:
        init_py = base_dir / "__init__.py"
        if init_py.is_file() and _is_inside_roots(init_py, roots):
            found.append(init_py.resolve())
        return found
    for idx in range(1, len(parts)):
        pkg_init = base_dir.joinpath(*parts[:idx], "__init__.py")
        if pkg_init.is_file() and _is_inside_roots(pkg_init, roots):
            found.append(pkg_init.resolve())
    target = base_dir.joinpath(*parts)
    file_cand = target.with_suffix(".py")
    if file_cand.is_file() and _is_inside_roots(file_cand, roots):
        found.append(file_cand.resolve())
    pkg_cand = target / "__init__.py"
    if pkg_cand.is_file() and _is_inside_roots(pkg_cand, roots):
        found.append(pkg_cand.resolve())
    return found


def worker_imports_webcompy_ui_or_flow(
    entry_source: pathlib.Path,
    search_roots: tuple[pathlib.Path, ...] | list[pathlib.Path] = (),
) -> bool:
    """Return whether a worker script or its reachable local modules import ``webcompy.ui`` or ``webcompy.flow``.

    Performs static AST analysis ignoring ``if TYPE_CHECKING:`` and
    ``if False:`` guarded branches (while still inspecting ``else`` branches).
    If ``entry_source`` is missing, unreadable, or has a syntax error, returns
    ``True`` conservatively so UI and flow modules are preserved.

    Args:
        entry_source: Path to the worker entrypoint Python source file.
        search_roots: Root directories searched when resolving reachable local
            module imports.

    Returns:
        ``True`` if ``webcompy.ui`` or ``webcompy.flow`` is imported directly
        or transitively (or cannot be statically ruled out), otherwise
        ``False``.

    """
    try:
        start = entry_source.resolve()
    except OSError:
        return True
    if not start.is_file():
        return True

    roots = tuple(r.resolve() for r in search_roots)
    visited: set[pathlib.Path] = set()
    stack: list[pathlib.Path] = [start]

    while stack:
        current = stack.pop()
        if current in visited:
            continue
        visited.add(current)

        try:
            source_bytes = current.read_bytes()
            tree = ast.parse(source_bytes, filename=str(current))
        except (OSError, SyntaxError):
            return True

        pending_nodes: list[ast.AST] = list(tree.body)
        while pending_nodes:
            node = pending_nodes.pop()
            if isinstance(node, ast.If):
                if not _is_ui_guard_exempt(node.test):
                    pending_nodes.extend(node.body)
                pending_nodes.extend(node.orelse)
                continue
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if (
                        alias.name == "webcompy.ui"
                        or alias.name.startswith("webcompy.ui.")
                        or alias.name == "webcompy.flow"
                        or alias.name.startswith("webcompy.flow.")
                    ):
                        return True
                    if roots:
                        parts = alias.name.split(".")
                        for root in roots:
                            stack.extend(_resolve_module_candidates(root, parts, roots))
                continue
            if isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if node.level == 0:
                    if (
                        mod == "webcompy.ui"
                        or mod.startswith("webcompy.ui.")
                        or mod == "webcompy.flow"
                        or mod.startswith("webcompy.flow.")
                    ):
                        return True
                    if mod == "webcompy" and any(alias.name in {"ui", "flow", "*"} for alias in node.names):
                        return True
                    if roots and mod:
                        parts = mod.split(".")
                        for root in roots:
                            stack.extend(_resolve_module_candidates(root, parts, roots))
                            for alias in node.names:
                                if alias.name != "*":
                                    stack.extend(_resolve_module_candidates(root, [*parts, alias.name], roots))
                elif roots:
                    base_dir = current.parent
                    for _ in range(node.level - 1):
                        base_dir = base_dir.parent
                    if _is_inside_roots(base_dir, roots) or base_dir.resolve() in roots:
                        parts = mod.split(".") if mod else []
                        stack.extend(_resolve_module_candidates(base_dir, parts, roots))
                        for alias in node.names:
                            if alias.name != "*":
                                stack.extend(_resolve_module_candidates(base_dir, [*parts, alias.name], roots))
                continue
            pending_nodes.extend(ast.iter_child_nodes(node))

    return False


def worker_imports_webcompy_ui(
    entry_source: pathlib.Path,
    search_roots: tuple[pathlib.Path, ...] | list[pathlib.Path] = (),
) -> bool:
    """Return whether a worker script or its reachable local modules import ``webcompy.ui``.

    This is a backward-compatible alias that delegates to
    ``worker_imports_webcompy_ui_or_flow`` and therefore also returns
    ``True`` for ``webcompy.flow``-only workers.

    Args:
        entry_source: Path to the worker entrypoint Python source file.
        search_roots: Root directories searched when resolving reachable local
            module imports.

    Returns:
        ``True`` if ``webcompy.ui`` or ``webcompy.flow`` is imported directly
        or transitively (or cannot be statically ruled out), otherwise
        ``False``.

    """
    return worker_imports_webcompy_ui_or_flow(entry_source, search_roots=search_roots)


def classify_dependencies(
    dependencies: list[str],
    pyodide_lock: dict,
    *,
    _config_hint: str = "WebComPyBuildConfig.dependencies",
) -> tuple[list[ClassifiedDependency], list[str], list[str]]:
    classified: list[ClassifiedDependency] = []
    errors: list[str] = []
    warnings: list[str] = []
    seen: dict[str, ClassifiedDependency] = {}

    for dep_name in dependencies:
        norm_name = _normalize_workspace_name(dep_name)
        if norm_name in _SERVER_ONLY_WORKSPACE_PACKAGES:
            errors.append(_server_only_error(dep_name, _config_hint))
            continue
        if norm_name in seen:
            continue
        pkg_info = pyodide_lock.get("packages", {}).get(dep_name)
        if pkg_info is not None:
            kind = _classify_from_pyodide_lock(dep_name, pyodide_lock)
            version = pkg_info.get("version", "0.0.0")
            file_name = pkg_info.get("file_name", "")
            sha256 = _get_pyodide_sha256(dep_name, pyodide_lock)
            if kind == PackageKind.WASM:
                classified_dep = ClassifiedDependency(
                    name=dep_name,
                    version=version,
                    source="explicit",
                    kind=PackageKind.WASM,
                    pyodide_file_name=file_name,
                    pyodide_sha256=sha256,
                    pkg_dir=None,
                )
            else:
                assert kind is not None
                pkg_dir = _find_package_dir(dep_name)
                classified_dep = ClassifiedDependency(
                    name=dep_name,
                    version=version,
                    source="explicit",
                    kind=kind,
                    pyodide_file_name=file_name,
                    pyodide_sha256=sha256,
                    pkg_dir=pkg_dir,
                )
            classified.append(classified_dep)
            seen[norm_name] = classified_dep
        else:
            pkg_dir = _find_package_dir(dep_name)
            if pkg_dir is None:
                errors.append(
                    f"Package '{dep_name}' not found locally and not in Pyodide CDN. "
                    f"Install it locally or add it to {_config_hint}."
                )
                continue
            if not _is_pure_python_package(pkg_dir):
                errors.append(
                    f"Package '{dep_name}' is a C extension and is not available in Pyodide. "
                    f"Consider using a pure-Python alternative."
                )
                continue
            version = _get_package_version(dep_name) or "0.0.0"
            classified_dep = ClassifiedDependency(
                name=dep_name,
                version=version,
                source="explicit",
                kind=PackageKind.LOCAL_PURE_PYTHON,
                pyodide_file_name=None,
                pyodide_sha256=None,
                pkg_dir=pkg_dir,
            )
            classified.append(classified_dep)
            seen[norm_name] = classified_dep

    _resolve_all_transitives(classified, seen, pyodide_lock, errors, warnings, _config_hint=_config_hint)

    return classified, errors, warnings


def classify_worker_dependencies(
    worker_dependencies: Mapping[str, list[str]],
    pyodide_lock: dict,
) -> tuple[dict[str, list[ClassifiedDependency]], list[str], list[str]]:
    classified_by_worker: dict[str, list[ClassifiedDependency]] = {}
    errors: list[str] = []
    warnings: list[str] = []
    for worker_name in sorted(worker_dependencies):
        deps = worker_dependencies[worker_name]
        if not deps:
            continue
        w_classified, w_errors, w_warnings = classify_dependencies(
            deps,
            pyodide_lock,
            _config_hint=f"WebComPyBuildConfig.workers[{worker_name!r}].dependencies",
        )
        classified_by_worker[worker_name] = w_classified
        errors.extend(f"[worker '{worker_name}'] {msg}" for msg in w_errors)
        warnings.extend(f"[worker '{worker_name}'] {msg}" for msg in w_warnings)
    return classified_by_worker, errors, warnings


def _resolve_all_transitives(
    classified: list[ClassifiedDependency],
    seen: dict[str, ClassifiedDependency],
    pyodide_lock: dict,
    errors: list[str],
    warnings: list[str],
    *,
    _config_hint: str = "WebComPyBuildConfig.dependencies",
) -> None:
    all_deps_to_process = list(classified)
    visited_for_transitive: set[str] = {_normalize_workspace_name(d.name) for d in classified}

    while all_deps_to_process:
        dep = all_deps_to_process.pop(0)
        dep_name = dep.name

        transitive_names = list(_resolve_transitive_deps_via_pyodide_lock(dep_name, pyodide_lock))

        if dep.kind == PackageKind.LOCAL_PURE_PYTHON and dep.pkg_dir is not None:
            local_transitives = _resolve_transitive_deps_local(dep_name)
            for lt in local_transitives:
                if lt not in transitive_names:
                    transitive_names.append(lt)

        for trans_name in transitive_names:
            trans_norm = _normalize_workspace_name(trans_name)
            if trans_norm in _SERVER_ONLY_WORKSPACE_PACKAGES:
                if trans_norm not in visited_for_transitive:
                    visited_for_transitive.add(trans_norm)
                    errors.append(_server_only_error(trans_name, _config_hint))
                continue
            if trans_norm in seen:
                continue
            if trans_norm in visited_for_transitive:
                continue
            visited_for_transitive.add(trans_norm)

            pkg_info = pyodide_lock.get("packages", {}).get(trans_name)
            if pkg_info is not None:
                kind = _classify_from_pyodide_lock(trans_name, pyodide_lock)
                version = pkg_info.get("version", "0.0.0")
                file_name = pkg_info.get("file_name", "")
                sha256 = _get_pyodide_sha256(trans_name, pyodide_lock)
                if kind == PackageKind.WASM:
                    classified_dep = ClassifiedDependency(
                        name=trans_name,
                        version=version,
                        source="transitive",
                        kind=PackageKind.WASM,
                        pyodide_file_name=file_name,
                        pyodide_sha256=sha256,
                        pkg_dir=None,
                    )
                else:
                    assert kind is not None
                    pkg_dir = _find_package_dir(trans_name)
                    classified_dep = ClassifiedDependency(
                        name=trans_name,
                        version=version,
                        source="transitive",
                        kind=kind,
                        pyodide_file_name=file_name,
                        pyodide_sha256=sha256,
                        pkg_dir=pkg_dir,
                    )
                classified.append(classified_dep)
                seen[trans_norm] = classified_dep
                all_deps_to_process.append(classified_dep)
            else:
                pkg_dir = _find_package_dir(trans_name)
                if pkg_dir is None:
                    warnings.append(
                        f"Transitive dependency '{trans_name}' not found locally "
                        f"and not in Pyodide CDN. Consider adding it to {_config_hint}."
                    )
                    continue
                if not _is_pure_python_package(pkg_dir):
                    continue
                version = _get_package_version(trans_name) or "0.0.0"
                classified_dep = ClassifiedDependency(
                    name=trans_name,
                    version=version,
                    source="transitive",
                    kind=PackageKind.LOCAL_PURE_PYTHON,
                    pyodide_file_name=None,
                    pyodide_sha256=None,
                    pkg_dir=pkg_dir,
                )
                classified.append(classified_dep)
                seen[trans_norm] = classified_dep
                all_deps_to_process.append(classified_dep)
