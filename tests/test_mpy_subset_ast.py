"""Static AST conformance tests for MicroPython v1.28 main-thread renderer modules."""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

MPY_DIR = Path(__file__).resolve().parent.parent / "packages" / "webcompy" / "src" / "webcompy" / "_mpy_renderer"

FORBIDDEN_IMPORTS = frozenset(
    {
        "__future__",
        "typing",
        "collections",
        "dataclasses",
        "contextvars",
        "contextlib",
        "enum",
        "uuid",
        "urllib",
        "importlib",
        "inspect",
        "dis",
        "re",
    }
)

FORBIDDEN_ASYNCIO_MEMBERS = frozenset({"wait_for", "Queue", "get_running_loop"})
BROWSER_ONLY_TOP_LEVEL = frozenset({"js", "pyscript", "pyodide"})


def _mpy_python_files() -> list[Path]:
    files = sorted(MPY_DIR.glob("*.py"))
    assert files, f"No Python files found under {MPY_DIR}"
    return files


def _iter_annotations(tree: ast.Module) -> list[tuple[int, ast.AST]]:
    found: list[tuple[int, ast.AST]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.returns is not None:
                found.append((node.returns.lineno, node.returns))
            args = node.args
            for arg in list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs):
                if arg.annotation is not None:
                    found.append((arg.annotation.lineno, arg.annotation))
            if args.vararg is not None and args.vararg.annotation is not None:
                found.append((args.vararg.annotation.lineno, args.vararg.annotation))
            if args.kwarg is not None and args.kwarg.annotation is not None:
                found.append((args.kwarg.annotation.lineno, args.kwarg.annotation))
        elif isinstance(node, ast.AnnAssign) and node.annotation is not None:
            found.append((node.annotation.lineno, node.annotation))
    return found


def test_mpy_renderer_forbidden_imports() -> None:
    violations: list[str] = []
    for path in _mpy_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root in FORBIDDEN_IMPORTS:
                        violations.append(f"{path.name}:{node.lineno}: forbidden import {alias.name!r}")
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module is not None:
                root = node.module.split(".")[0]
                if root in FORBIDDEN_IMPORTS:
                    violations.append(f"{path.name}:{node.lineno}: forbidden import from {node.module!r}")
                if root == "asyncio":
                    for alias in node.names:
                        if alias.name in FORBIDDEN_ASYNCIO_MEMBERS:
                            violations.append(f"{path.name}:{node.lineno}: forbidden asyncio.{alias.name}")
    assert not violations, "\n".join(violations)


def test_mpy_renderer_forbidden_syntax_and_asyncio() -> None:
    violations: list[str] = []
    for path in _mpy_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Match):
                violations.append(f"{path.name}:{node.lineno}: match/case is unsupported in MicroPython")
            if hasattr(ast, "TypeAlias") and isinstance(node, ast.TypeAlias):
                violations.append(f"{path.name}:{node.lineno}: type statement is unsupported in MicroPython")
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and getattr(
                node, "type_params", None
            ):
                violations.append(f"{path.name}:{node.lineno}: PEP 695 type_params are unsupported in MicroPython")
            if isinstance(node, ast.Dict) and any(key is None for key in node.keys):
                violations.append(
                    f"{path.name}:{node.lineno}: PEP 448 dict literal unpacking is unsupported in MicroPython"
                )
            if isinstance(node, (ast.List, ast.Tuple, ast.Set)) and any(
                isinstance(el, ast.Starred) for el in node.elts
            ):
                violations.append(
                    f"{path.name}:{node.lineno}: PEP 448 sequence literal unpacking is unsupported in MicroPython"
                )
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "asyncio"
                and node.attr in FORBIDDEN_ASYNCIO_MEMBERS
            ):
                violations.append(f"{path.name}:{node.lineno}: asyncio.{node.attr} is unsupported in MicroPython")
        for lineno, ann in _iter_annotations(tree):
            for sub in ast.walk(ann):
                if isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.BitOr):
                    violations.append(f"{path.name}:{lineno}: union annotation (`|`) crashes MicroPython at runtime")
                if isinstance(sub, ast.Subscript):
                    violations.append(
                        f"{path.name}:{lineno}: generic subscript annotation crashes MicroPython at runtime"
                    )
    assert not violations, "\n".join(violations)


def test_mpy_renderer_cpython_importable_no_top_level_browser_imports() -> None:
    violations: list[str] = []
    for path in _mpy_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for stmt in tree.body:
            if isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    if alias.name.split(".")[0] in BROWSER_ONLY_TOP_LEVEL:
                        violations.append(f"{path.name}:{stmt.lineno}: top-level import {alias.name!r}")
            elif (
                isinstance(stmt, ast.ImportFrom)
                and stmt.level == 0
                and stmt.module
                and stmt.module.split(".")[0] in BROWSER_ONLY_TOP_LEVEL
            ):
                violations.append(f"{path.name}:{stmt.lineno}: top-level import from {stmt.module!r}")
        mod_name = "webcompy._mpy_renderer" if path.name == "__init__.py" else f"webcompy._mpy_renderer.{path.stem}"
        importlib.import_module(mod_name)
    assert not violations, "\n".join(violations)


def test_mpy_renderer_contains_all_manifest_modules() -> None:
    from webcompy._mpy_renderer._sources import MPY_RENDERER_MODULES, iter_mpy_renderer_sources

    found = {p.name for p in _mpy_python_files()}
    assert set(MPY_RENDERER_MODULES).issubset(found)
    sources = iter_mpy_renderer_sources()
    assert [name for name, _src in sources] == list(MPY_RENDERER_MODULES)
    assert all(isinstance(src, str) and len(src) > 0 for _name, src in sources)
