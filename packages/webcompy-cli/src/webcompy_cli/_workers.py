"""Worker bootstrap validation and script code generation for CLI builds."""

from __future__ import annotations

import hashlib
import json
import keyword
import re
from pathlib import Path
from typing import TYPE_CHECKING

from webcompy.exception import WebComPyException
from webcompy_server._html import _split_zip_import_paths

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from webcompy.app._app import WebComPyApp

_WORKER_SCRIPT_MEDIA_TYPE = "text/x-python; charset=utf-8"


def _parse_entrypoint(entrypoint: str) -> tuple[str, str]:
    raw = entrypoint.strip()
    if raw.count(":") != 1:
        raise WebComPyException(f"Invalid worker entrypoint {entrypoint!r}: expected '<module>:<attr>' notation.")
    module, attr = raw.split(":", 1)
    if not module or not attr:
        raise WebComPyException(
            f"Invalid worker entrypoint {entrypoint!r}: module and attribute names must be non-empty."
        )
    mod_parts = module.split(".")
    attr_parts = attr.split(".")
    if not all(part.isidentifier() and not keyword.iskeyword(part) for part in (*mod_parts, *attr_parts)):
        raise WebComPyException(
            f"Invalid worker entrypoint {entrypoint!r}: every module and attribute segment must be a valid Python identifier."
        )
    return module, attr


def _validate_entrypoint_source(module: str, app_package_path: Path | None) -> None:
    if app_package_path is None:
        return
    parts = module.split(".")
    if parts[0] != app_package_path.name:
        return
    if len(parts) == 1:
        init_path = app_package_path / "__init__.py"
        if not init_path.is_file():
            raise WebComPyException(
                f"Worker entrypoint module {module!r} not found under {app_package_path}: missing '__init__.py'."
            )
        return
    rel_base = app_package_path.joinpath(*parts[1:])
    if rel_base.with_suffix(".py").is_file() or (rel_base / "__init__.py").is_file():
        return
    raise WebComPyException(
        f"Worker entrypoint module {module!r} not found under {app_package_path}: "
        f"expected '{rel_base.with_suffix('.py')}' or '{rel_base / '__init__.py'}'."
    )


def _worker_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "-", name.strip().lower()).strip("-_")
    return slug or "worker"


def generate_worker_bootstrap_source(
    module: str,
    attr: str,
    *,
    use_files_zip: bool,
    extra_wheel_filenames: Sequence[str] | None = None,
    has_worker_deps: bool = False,
) -> str:
    """Generate the PyScript worker bootstrap Python script source.

    Args:
        module: Dotted module path containing the target ``WebWorker``.
        attr: Attribute name (or dotted attribute path) resolving to the worker.
        use_files_zip: Whether the main bundle uses zip files unpacked into CWD.
        extra_wheel_filenames: Split-archive filenames when ``wheel_mode="split"``.
        has_worker_deps: Whether the worker has a per-worker dependency archive
            extracted into ``./_wc_worker_deps``.

    Returns:
        Deterministic UTF-8 Python source code ending with a trailing newline.

    """
    lines: list[str] = []
    if use_files_zip or has_worker_deps:
        lines.append("import sys")
        if use_files_zip and extra_wheel_filenames:
            import_paths = _split_zip_import_paths(extra_wheel_filenames)
            if has_worker_deps:
                import_paths = ["./_wc_worker_deps", *import_paths]
            lines.append(f"sys.path[:0] = {json.dumps(import_paths)}")
        elif use_files_zip:
            lines.append('if "." not in sys.path:')
            lines.append('    sys.path.insert(0, ".")')
            if has_worker_deps:
                lines.append('if "./_wc_worker_deps" not in sys.path:')
                lines.append('    sys.path.insert(0, "./_wc_worker_deps")')
        elif has_worker_deps:
            lines.append('if "./_wc_worker_deps" not in sys.path:')
            lines.append('    sys.path.insert(0, "./_wc_worker_deps")')
    lines.append("import importlib")
    lines.append("")
    lines.append("from webcompy.worker._definition import WebWorker")
    lines.append("from webcompy.worker._runtime import run_worker")
    lines.append("")
    lines.append(f"_mod = importlib.import_module({module!r})")
    lines.append("_target = _mod")
    lines.append(f"for _part in {tuple(attr.split('.'))!r}:")
    lines.append("    _target = getattr(_target, _part)")
    entrypoint_repr = repr(f"{module}:{attr}")
    lines.append("if not isinstance(_target, WebWorker):")
    lines.append(
        f'    raise TypeError(f"Worker entrypoint {entrypoint_repr} resolved to {{type(_target).__name__}}, expected WebWorker")'
    )
    lines.append("run_worker(_target)")
    return "\n".join(lines) + "\n"


def resolve_worker_scripts(
    app: WebComPyApp,
    *,
    app_package_path: Path | None,
    use_files_zip: bool,
    extra_wheel_filenames: Sequence[str] | None = None,
    worker_dep_archives: Mapping[str, str] | None = None,
) -> tuple[dict[str, tuple[bytes, str]] | None, dict[str, str] | None]:
    """Resolve and validate generated bootstrap scripts for registered workers.

    Inspects ``app._worker_registry`` directly without triggering lazy registry
    creation so applications without workers avoid importing worker runtime code.

    Args:
        app: Application instance to inspect.
        app_package_path: Application package directory on disk for static validation.
        use_files_zip: Whether the build bundles Python files via ``files`` zip archives.
        extra_wheel_filenames: Split archive filenames when ``wheel_mode="split"``.
        worker_dep_archives: Optional mapping of worker name to generated
            dependency zip archive filename.

    Returns:
        Tuple of ``(worker_script_files, worker_script_map)``, or ``(None, None)``
        when no bootstrap scripts need to be generated.

    Raises:
        WebComPyException: If a worker lacks both ``script`` and ``entrypoint``,
            has invalid ``entrypoint`` syntax, misses its source file, or produces a
            filename collision.

    """
    registry = getattr(app, "_worker_registry", None)
    if registry is None or len(registry) == 0:
        return None, None

    files: dict[str, tuple[bytes, str]] = {}
    script_map: dict[str, str] = {}
    seen_owners: dict[str, str] = {}

    for worker in sorted(registry, key=lambda w: w.name):
        script = (worker.script or "").strip()
        if script:
            continue
        entrypoint = (worker.entrypoint or "").strip()
        if not entrypoint:
            raise WebComPyException(
                f"Registered WebWorker {worker.name!r} must specify either 'script' or 'entrypoint'."
            )
        module, attr = _parse_entrypoint(entrypoint)
        _validate_entrypoint_source(module, app_package_path)
        has_worker_deps = bool(worker_dep_archives and worker.name in worker_dep_archives)
        source = generate_worker_bootstrap_source(
            module,
            attr,
            use_files_zip=use_files_zip,
            extra_wheel_filenames=extra_wheel_filenames,
            has_worker_deps=has_worker_deps,
        )
        payload = source.encode("utf-8")
        digest = hashlib.sha256(payload).hexdigest()[:8]
        filename = f"{_worker_slug(worker.name)}-{digest}.py"
        if filename in files and files[filename][0] != payload:
            raise WebComPyException(
                f"Generated worker bootstrap filename collision {filename!r} between workers "
                f"{seen_owners[filename]!r} and {worker.name!r}."
            )
        seen_owners[filename] = worker.name
        files[filename] = (payload, _WORKER_SCRIPT_MEDIA_TYPE)
        script_map[worker.name] = filename

    if not files:
        return None, None
    return files, script_map
