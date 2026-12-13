"""Worker bootstrap validation and script code generation for CLI builds."""

from __future__ import annotations

import ast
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
EXECUTOR_WORKER_NAME = "__webcompy_executor__"
EXECUTOR_WORKER_SCRIPT_PREFIX = "_wc_executor-"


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


def _collect_target_names(target: ast.expr, names: set[str]) -> None:
    if isinstance(target, ast.Name):
        names.add(target.id)
    elif isinstance(target, (ast.Tuple, ast.List)):
        for elt in target.elts:
            _collect_target_names(elt, names)
    elif isinstance(target, ast.Starred):
        _collect_target_names(target.value, names)


def _collect_pattern_names(pattern: ast.pattern, names: set[str]) -> None:
    if isinstance(pattern, ast.MatchAs):
        if pattern.name:
            names.add(pattern.name)
        if pattern.pattern is not None:
            _collect_pattern_names(pattern.pattern, names)
    elif isinstance(pattern, ast.MatchStar):
        if pattern.name:
            names.add(pattern.name)
    elif isinstance(pattern, ast.MatchSequence):
        for pat in pattern.patterns:
            _collect_pattern_names(pat, names)
    elif isinstance(pattern, ast.MatchMapping):
        for pat in pattern.patterns:
            _collect_pattern_names(pat, names)
        if pattern.rest:
            names.add(pattern.rest)
    elif isinstance(pattern, ast.MatchClass):
        for pat in pattern.patterns:
            _collect_pattern_names(pat, names)
        for pat in pattern.kwd_patterns:
            _collect_pattern_names(pat, names)
    elif isinstance(pattern, ast.MatchOr):
        for pat in pattern.patterns:
            _collect_pattern_names(pat, names)


def _scan_named_exprs(node: ast.AST, names: set[str]) -> None:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
        return
    if isinstance(node, ast.NamedExpr):
        names.add(node.target.id)
    for child in ast.iter_child_nodes(node):
        _scan_named_exprs(child, names)


def _is_type_checking_guard(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )


def _is_name_main_guard(test: ast.expr) -> bool:
    if not isinstance(test, ast.Compare) or len(test.ops) != 1 or len(test.comparators) != 1:
        return False
    if not isinstance(test.ops[0], ast.Eq):
        return False
    left, right = test.left, test.comparators[0]
    return any(
        isinstance(a, ast.Name) and a.id == "__name__" and isinstance(b, ast.Constant) and b.value == "__main__"
        for a, b in ((left, right), (right, left))
    )


def _is_exempt_if_guard(test: ast.expr) -> bool:
    if _is_type_checking_guard(test) or _is_name_main_guard(test):
        return True
    return isinstance(test, ast.Constant) and test.value is False


def _collect_module_exports(stmts: Sequence[ast.stmt], names: set[str]) -> bool:
    has_dynamic = False
    for stmt in stmts:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(stmt.name)
            if stmt.name == "__getattr__":
                has_dynamic = True
        elif isinstance(stmt, ast.ClassDef):
            names.add(stmt.name)
        elif isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                _collect_target_names(target, names)
            _scan_named_exprs(stmt.value, names)
        elif isinstance(stmt, ast.AnnAssign):
            if stmt.value is not None:
                _collect_target_names(stmt.target, names)
                _scan_named_exprs(stmt.value, names)
        elif isinstance(stmt, ast.AugAssign):
            _collect_target_names(stmt.target, names)
            _scan_named_exprs(stmt.value, names)
        elif isinstance(stmt, ast.Import):
            for alias in stmt.names:
                names.add(alias.asname or alias.name.split(".", 1)[0])
        elif isinstance(stmt, ast.ImportFrom):
            for alias in stmt.names:
                if alias.name == "*":
                    has_dynamic = True
                else:
                    names.add(alias.asname or alias.name)
        elif isinstance(stmt, ast.If):
            if not _is_exempt_if_guard(stmt.test):
                _scan_named_exprs(stmt.test, names)
                if _collect_module_exports(stmt.body, names):
                    has_dynamic = True
            if _collect_module_exports(stmt.orelse, names):
                has_dynamic = True
        elif isinstance(stmt, (ast.Try, ast.TryStar)):
            if _collect_module_exports(stmt.body, names):
                has_dynamic = True
            for handler in stmt.handlers:
                if handler.name:
                    names.add(handler.name)
                if _collect_module_exports(handler.body, names):
                    has_dynamic = True
            if _collect_module_exports(stmt.orelse, names):
                has_dynamic = True
            if _collect_module_exports(stmt.finalbody, names):
                has_dynamic = True
        elif isinstance(stmt, (ast.With, ast.AsyncWith)):
            for item in stmt.items:
                _scan_named_exprs(item.context_expr, names)
                if item.optional_vars is not None:
                    _collect_target_names(item.optional_vars, names)
            if _collect_module_exports(stmt.body, names):
                has_dynamic = True
        elif isinstance(stmt, (ast.For, ast.AsyncFor)):
            _scan_named_exprs(stmt.iter, names)
            _collect_target_names(stmt.target, names)
            if _collect_module_exports(stmt.body, names):
                has_dynamic = True
            if _collect_module_exports(stmt.orelse, names):
                has_dynamic = True
        elif isinstance(stmt, ast.Match):
            _scan_named_exprs(stmt.subject, names)
            for case in stmt.cases:
                _collect_pattern_names(case.pattern, names)
                if case.guard is not None:
                    _scan_named_exprs(case.guard, names)
                if _collect_module_exports(case.body, names):
                    has_dynamic = True
        elif isinstance(stmt, ast.While):
            _scan_named_exprs(stmt.test, names)
            if _collect_module_exports(stmt.body, names):
                has_dynamic = True
            if _collect_module_exports(stmt.orelse, names):
                has_dynamic = True
        else:
            _scan_named_exprs(stmt, names)
    return has_dynamic


def _collect_run_worker_aliases(stmts: Sequence[ast.stmt], aliases: set[str]) -> None:
    for stmt in stmts:
        if isinstance(stmt, ast.ImportFrom):
            for alias in stmt.names:
                if alias.name == "run_worker":
                    aliases.add(alias.asname or alias.name)
        elif isinstance(stmt, ast.If):
            if not _is_exempt_if_guard(stmt.test):
                _collect_run_worker_aliases(stmt.body, aliases)
            _collect_run_worker_aliases(stmt.orelse, aliases)
        elif isinstance(stmt, (ast.Try, ast.TryStar)):
            _collect_run_worker_aliases(stmt.body, aliases)
            for handler in stmt.handlers:
                _collect_run_worker_aliases(handler.body, aliases)
            _collect_run_worker_aliases(stmt.orelse, aliases)
            _collect_run_worker_aliases(stmt.finalbody, aliases)
        elif isinstance(stmt, (ast.With, ast.AsyncWith, ast.For, ast.AsyncFor, ast.While)):
            _collect_run_worker_aliases(stmt.body, aliases)
        elif isinstance(stmt, ast.Match):
            for case in stmt.cases:
                _collect_run_worker_aliases(case.body, aliases)


def _check_import_time_run_worker_calls(
    node: ast.AST,
    aliases: set[str],
    source_path: Path,
    module: str,
) -> None:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        for dec in node.decorator_list:
            _check_import_time_run_worker_calls(dec, aliases, source_path, module)
        for default in (*node.args.defaults, *(d for d in node.args.kw_defaults if d is not None)):
            _check_import_time_run_worker_calls(default, aliases, source_path, module)
        return
    if isinstance(node, ast.ClassDef):
        for expr in (*node.decorator_list, *node.bases):
            _check_import_time_run_worker_calls(expr, aliases, source_path, module)
        for kw in node.keywords:
            _check_import_time_run_worker_calls(kw.value, aliases, source_path, module)
        for child_stmt in node.body:
            _check_import_time_run_worker_calls(child_stmt, aliases, source_path, module)
        return
    if isinstance(node, ast.Lambda):
        for default in (*node.args.defaults, *(d for d in node.args.kw_defaults if d is not None)):
            _check_import_time_run_worker_calls(default, aliases, source_path, module)
        return
    if isinstance(node, ast.If):
        _check_import_time_run_worker_calls(node.test, aliases, source_path, module)
        if not _is_exempt_if_guard(node.test):
            for child_stmt in node.body:
                _check_import_time_run_worker_calls(child_stmt, aliases, source_path, module)
        for child_stmt in node.orelse:
            _check_import_time_run_worker_calls(child_stmt, aliases, source_path, module)
        return
    if isinstance(node, ast.Call):
        called_name: str | None = None
        if isinstance(node.func, ast.Name) and node.func.id in aliases:
            called_name = node.func.id
        elif isinstance(node.func, ast.Attribute) and node.func.attr == "run_worker":
            called_name = "run_worker"
        if called_name is not None:
            raise WebComPyException(
                f"External worker entrypoint {module!r} ({source_path}:{node.lineno}) calls '{called_name}()' "
                "at module top level. WebComPy's generated worker script calls run_worker() automatically after "
                "importing the entrypoint; remove the top-level run_worker() call or move it under "
                "'if __name__ == \"__main__\":'."
            )
    for child in ast.iter_child_nodes(node):
        _check_import_time_run_worker_calls(child, aliases, source_path, module)


def _validate_external_entrypoint_ast(source_path: Path, module: str, attr: str) -> None:
    try:
        source_bytes = source_path.read_bytes()
        tree = ast.parse(source_bytes, filename=str(source_path))
    except SyntaxError as exc:
        raise WebComPyException(
            f"Syntax error in external worker entrypoint module {module!r} ({source_path}:{exc.lineno}): {exc.msg}"
        ) from exc

    if attr:
        top_attr = attr.split(".", 1)[0]
        bound_names: set[str] = set()
        has_dynamic = _collect_module_exports(tree.body, bound_names)
        if not has_dynamic and top_attr not in bound_names:
            raise WebComPyException(
                f"External worker entrypoint {f'{module}:{attr}'!r} in {source_path} does not define or export "
                f"attribute {top_attr!r}."
            )

    run_worker_aliases: set[str] = {"run_worker"}
    _collect_run_worker_aliases(tree.body, run_worker_aliases)
    _check_import_time_run_worker_calls(tree, run_worker_aliases, source_path, module)


def _validate_entrypoint_source(
    module: str,
    app_package_path: Path | None,
    *,
    attr: str = "",
    external_package: tuple[str, Path] | None = None,
) -> None:
    if external_package is not None:
        pkg_name, pkg_dir = external_package
        parts = module.split(".")
        if parts[0] != pkg_name:
            raise WebComPyException(
                f"Worker entrypoint module {module!r} must reference external package {pkg_name!r} at {pkg_dir}."
            )
        init_path = pkg_dir / "__init__.py"
        if not init_path.is_file():
            raise WebComPyException(
                f"External worker entrypoint module {module!r} not found under {pkg_dir}: missing '__init__.py'."
            )
        if len(parts) == 1:
            source_path = init_path
        else:
            for idx in range(1, len(parts) - 1):
                intermediate_init = pkg_dir.joinpath(*parts[1 : idx + 1]) / "__init__.py"
                if not intermediate_init.is_file():
                    raise WebComPyException(
                        f"External worker entrypoint module {module!r} not found under {pkg_dir}: "
                        f"missing '{intermediate_init}'."
                    )
            rel_base = pkg_dir.joinpath(*parts[1:])
            if (rel_base / "__init__.py").is_file():
                source_path = rel_base / "__init__.py"
            elif rel_base.with_suffix(".py").is_file():
                source_path = rel_base.with_suffix(".py")
            else:
                raise WebComPyException(
                    f"External worker entrypoint module {module!r} not found under {pkg_dir}: "
                    f"expected '{rel_base.with_suffix('.py')}' or '{rel_base / '__init__.py'}'."
                )
        _validate_external_entrypoint_ast(source_path, module, attr)
        return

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


APP_WORKER_NAME = "__app__"
"""Reserved logical worker name identifying the hybrid Pyodide App Worker."""

APP_WORKER_SCRIPT_PREFIX = "_wc_app_worker-"
"""Reserved filename prefix for generated hybrid App Worker bootstrap scripts."""


def generate_app_worker_bootstrap_source(
    app_package_name: str,
    app_var: str = "app",
    *,
    use_files_zip: bool = False,
    extra_wheel_filenames: Sequence[str] | None = None,
    profile: bool = False,
) -> str:
    """Generate the Pyodide App Worker bootstrap Python script source.

    Configures ``sys.path`` identically to the main bundle when booting from
    ``files``-mode zip archives, imports the application object from
    ``{app_package_name}.app``, optionally records ``pyscript_ready`` timing,
    and delegates lifecycle setup to :func:`webcompy.ports._remote._boot.run_app_worker`.

    Args:
        app_package_name: Importable name of the application package.
        app_var: Attribute name holding the :class:`WebComPyApp` instance inside
            ``{app_package_name}.app``.
        use_files_zip: Whether the worker boots from zip archives unpacked into
            CWD rather than ``packages`` wheel installation.
        extra_wheel_filenames: Split-mode archive filenames prepended via
            :func:`_split_zip_import_paths` when ``wheel_mode="split"``.
        profile: Whether to record ``pyscript_ready`` startup timing on
            ``app._profile_data``.

    Returns:
        Deterministic UTF-8 Python source code ending with a trailing newline.

    """
    lines: list[str] = []
    if use_files_zip:
        lines.append("import sys")
        if extra_wheel_filenames:
            import_paths = _split_zip_import_paths(extra_wheel_filenames)
            lines.append(f"sys.path[:0] = {json.dumps(import_paths)}")
        else:
            lines.append('if "." not in sys.path:')
            lines.append('    sys.path.insert(0, ".")')
    if profile:
        lines.append("import time")
        lines.append("_pyscript_ready = time.perf_counter()")
    lines.append("import importlib")
    lines.append("")
    lines.append("from webcompy.ports._remote._boot import run_app_worker")
    lines.append("")
    lines.append(f"_app_mod = importlib.import_module({f'{app_package_name}.app'!r})")
    lines.append(f"_app_instance = getattr(_app_mod, {app_var!r})")
    if profile:
        lines.append('_app_instance._profile_data["pyscript_ready"] = _pyscript_ready')
    lines.append("run_app_worker(_app_instance)")
    return "\n".join(lines) + "\n"


def resolve_worker_scripts(
    app: WebComPyApp,
    *,
    app_package_path: Path | None,
    use_files_zip: bool,
    extra_wheel_filenames: Sequence[str] | None = None,
    worker_dep_archives: Mapping[str, str] | None = None,
    worker_package_dirs: Mapping[str, tuple[str, Path]] | None = None,
) -> tuple[dict[str, tuple[bytes, str]], dict[str, str]]:
    """Resolve and validate generated bootstrap scripts for registered workers.

    Inspects ``app._worker_registry`` directly without triggering lazy registry
    creation so applications without user workers avoid importing worker runtime
    code at build time, while unconditionally emitting the built-in executor
    worker bootstrap script.

    Args:
        app: Application instance to inspect.
        app_package_path: Application package directory on disk for static validation.
        use_files_zip: Whether the build bundles Python files via ``files`` zip archives.
        extra_wheel_filenames: Split archive filenames when ``wheel_mode="split"``.
        worker_dep_archives: Optional mapping of worker name to generated
            dependency zip archive filename.
        worker_package_dirs: Optional mapping of worker name to
            ``(package_name, package_dir)`` for external worker packages
            checked via AST validation without CPython import.

    Returns:
        Tuple of ``(worker_script_files, worker_script_map)`` sorted by key,
        always including the built-in ``"__webcompy_executor__"`` entry.

    Raises:
        WebComPyException: If a worker uses a reserved name/filename, lacks both
            ``script`` and ``entrypoint``, has invalid ``entrypoint`` syntax,
            misses its source file, fails external AST validation, or produces a
            filename collision.

    """
    files: dict[str, tuple[bytes, str]] = {}
    script_map: dict[str, str] = {}
    seen_owners: dict[str, str] = {}

    registry = getattr(app, "_worker_registry", None)
    if registry is not None and len(registry) > 0:
        for worker in sorted(registry, key=lambda w: w.name):
            if worker.name == APP_WORKER_NAME:
                raise WebComPyException(f"Worker name {APP_WORKER_NAME!r} is reserved for the hybrid App Worker.")
            if worker.name == EXECUTOR_WORKER_NAME:
                raise WebComPyException(
                    f"Worker name {EXECUTOR_WORKER_NAME!r} is reserved for the built-in executor worker."
                )
            script = (worker.script or "").strip()
            if script:
                continue
            entrypoint = (worker.entrypoint or "").strip()
            if not entrypoint:
                raise WebComPyException(
                    f"Registered WebWorker {worker.name!r} must specify either 'script' or 'entrypoint'."
                )
            module, attr = _parse_entrypoint(entrypoint)
            ext_pkg = worker_package_dirs.get(worker.name) if worker_package_dirs else None
            _validate_entrypoint_source(
                module,
                app_package_path,
                attr=attr,
                external_package=ext_pkg,
            )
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
            if filename.startswith(APP_WORKER_SCRIPT_PREFIX):
                raise WebComPyException(
                    f"Generated worker filename {filename!r} collides with reserved prefix {APP_WORKER_SCRIPT_PREFIX!r}."
                )
            if filename.startswith(EXECUTOR_WORKER_SCRIPT_PREFIX):
                raise WebComPyException(
                    f"Generated worker filename {filename!r} collides with reserved prefix "
                    f"{EXECUTOR_WORKER_SCRIPT_PREFIX!r}."
                )
            if filename in files and files[filename][0] != payload:
                raise WebComPyException(
                    f"Generated worker bootstrap filename collision {filename!r} between workers "
                    f"{seen_owners[filename]!r} and {worker.name!r}."
                )
            seen_owners[filename] = worker.name
            files[filename] = (payload, _WORKER_SCRIPT_MEDIA_TYPE)
            script_map[worker.name] = filename

    exec_source = generate_worker_bootstrap_source(
        "webcompy.worker._executor_worker",
        "executor_worker",
        use_files_zip=use_files_zip,
        extra_wheel_filenames=extra_wheel_filenames,
        has_worker_deps=False,
    )
    exec_payload = exec_source.encode("utf-8")
    exec_digest = hashlib.sha256(exec_payload).hexdigest()[:8]
    exec_filename = f"{EXECUTOR_WORKER_SCRIPT_PREFIX}{exec_digest}.py"
    if exec_filename in files and files[exec_filename][0] != exec_payload:
        raise WebComPyException(
            f"Generated worker bootstrap filename collision {exec_filename!r} between workers "
            f"{seen_owners[exec_filename]!r} and {EXECUTOR_WORKER_NAME!r}."
        )
    files[exec_filename] = (exec_payload, _WORKER_SCRIPT_MEDIA_TYPE)
    script_map[EXECUTOR_WORKER_NAME] = exec_filename
    return dict(sorted(files.items())), dict(sorted(script_map.items()))
