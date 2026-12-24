"""AST transformation, caching, and closure-preserving reconstruction for reactive_view."""

from __future__ import annotations
import __future__

import ast
import copy
import inspect
import textwrap
import types
from collections.abc import Callable
from types import CodeType, FunctionType
from typing import Any, TypeVar
from weakref import WeakKeyDictionary

_COMPILED_VIEW_CACHE: WeakKeyDictionary[CodeType, CodeType] = WeakKeyDictionary()
_NO_CHANGE_SENTINEL: CodeType = compile("", "<webcompy-reactive-view-noop>", "exec")
_FUTURE_ANNOTATIONS_FLAG: int = __future__.annotations.compiler_flag
_OUTER_NAME = "_wc_outer"
_OUTER_LOCALS_PREFIX = f"{_OUTER_NAME}.<locals>."

_NodeT = TypeVar("_NodeT", bound=ast.AST)


def _loc(node: _NodeT, src: ast.AST) -> _NodeT:
    ast.copy_location(node, src)
    lineno = getattr(src, "lineno", None)
    if lineno is not None:
        end_lineno = getattr(src, "end_lineno", None)
        node.end_lineno = max(lineno, end_lineno or lineno)
        end_col = getattr(src, "end_col_offset", None)
        if end_col is not None:
            node.end_col_offset = end_col
    return node


def _view_error(message: str, filename: str, lineno: int) -> Exception:
    from webcompy.components._libs import WebComPyComponentException

    return WebComPyComponentException(f"{filename}:{lineno}: {message}")


def _code_references_name(code: CodeType, name: str) -> bool:
    if name in code.co_names or name in code.co_freevars or name in code.co_varnames:
        return True
    return any(isinstance(const, CodeType) and _code_references_name(const, name) for const in code.co_consts)


def _get_runtime_helpers() -> dict[str, Any]:
    return {}


def _load_function_ast(fn: FunctionType) -> ast.FunctionDef | ast.AsyncFunctionDef:
    from webcompy.components._libs import WebComPyComponentException

    try:
        lines, start_lineno = inspect.getsourcelines(fn)
    except (OSError, TypeError, IndentationError) as exc:
        raise WebComPyComponentException(
            f"Function '{fn.__qualname__}' uses 'reactive_view', which requires importable .py source code."
        ) from exc

    source = textwrap.dedent("".join(lines))
    try:
        module = ast.parse(source, filename=fn.__code__.co_filename)
    except SyntaxError as exc:
        raise WebComPyComponentException(
            f"Failed to parse source for '{fn.__qualname__}' ({fn.__code__.co_filename}:{start_lineno}): {exc}"
        ) from exc

    ast.increment_lineno(module, start_lineno - 1)
    if len(module.body) != 1 or not isinstance(module.body[0], (ast.FunctionDef, ast.AsyncFunctionDef)):
        raise WebComPyComponentException(
            f"Could not locate function definition for '{fn.__qualname__}' in {fn.__code__.co_filename}:{start_lineno}."
        )
    return module.body[0]


def _clear_signature_eval_nodes(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
    fn_node.decorator_list = []
    fn_node.returns = None
    args = fn_node.args
    for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs):
        arg.annotation = None
    if args.vararg is not None:
        args.vararg.annotation = None
    if args.kwarg is not None:
        args.kwarg.annotation = None
    args.defaults = [ast.Constant(value=None) for _ in args.defaults]
    args.kw_defaults = [ast.Constant(value=None) if default is not None else None for default in args.kw_defaults]


def _rewrite_code_qualname(code: CodeType, outer_prefix: str, target_prefix: str) -> CodeType:
    new_consts = tuple(
        _rewrite_code_qualname(const, outer_prefix, target_prefix) if isinstance(const, CodeType) else const
        for const in code.co_consts
    )
    qualname = code.co_qualname
    if qualname.startswith(outer_prefix):
        qualname = target_prefix + qualname[len(outer_prefix) :]
    if qualname != code.co_qualname or new_consts != code.co_consts:
        return code.replace(co_qualname=qualname, co_consts=new_consts)
    return code


def _compile_transformed_code(
    fn: FunctionType,
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef,
    helper_names: tuple[str, ...],
) -> CodeType:
    from webcompy.components._libs import WebComPyComponentException

    copied = copy.deepcopy(fn_node)
    _clear_signature_eval_nodes(copied)

    param_names: list[str] = []
    for name in (*fn.__code__.co_freevars, *helper_names):
        if name not in param_names:
            param_names.append(name)

    outer_args = ast.arguments(
        posonlyargs=[],
        args=[ast.arg(arg=name) for name in param_names],
        kwonlyargs=[],
        kw_defaults=[],
        defaults=[],
    )
    ret_lineno = copied.end_lineno or copied.lineno
    ret_stmt = ast.Return(
        value=ast.Name(id=copied.name, ctx=ast.Load()),
        lineno=ret_lineno,
        col_offset=0,
        end_lineno=ret_lineno,
        end_col_offset=0,
    )
    outer_fn = ast.FunctionDef(
        name=_OUTER_NAME,
        args=outer_args,
        body=[copied, ret_stmt],
        decorator_list=[],
        returns=None,
        type_comment=None,
        type_params=[],
        lineno=copied.lineno,
        col_offset=0,
        end_lineno=ret_lineno,
        end_col_offset=copied.end_col_offset or 0,
    )
    module = ast.Module(body=[outer_fn], type_ignores=[])
    ast.fix_missing_locations(module)

    flags = fn.__code__.co_flags & _FUTURE_ANNOTATIONS_FLAG
    compiled_mod = compile(module, fn.__code__.co_filename, "exec", flags=flags)

    outer_code = next(
        (const for const in compiled_mod.co_consts if isinstance(const, CodeType) and const.co_name == _OUTER_NAME),
        None,
    )
    if outer_code is None:
        raise WebComPyComponentException(f"Failed to compile synthetic wrapper for '{fn.__qualname__}'.")

    inner_code = next(
        (const for const in outer_code.co_consts if isinstance(const, CodeType) and const.co_name == copied.name),
        None,
    )
    if inner_code is None:
        raise WebComPyComponentException(f"Failed to extract transformed code object for '{fn.__qualname__}'.")

    target_prefix = fn.__qualname__.rsplit(".", 1)[0] + "." if "." in fn.__qualname__ else ""
    return _rewrite_code_qualname(inner_code, _OUTER_LOCALS_PREFIX, target_prefix)


def _rebuild_function(
    fn: FunctionType,
    transformed_code: CodeType,
    helpers: dict[str, Any],
) -> FunctionType:
    from webcompy.components._libs import WebComPyComponentException

    orig_cells = dict(zip(fn.__code__.co_freevars, fn.__closure__ or (), strict=True))
    closure_cells: list[types.CellType] = []
    for name in transformed_code.co_freevars:
        if name in orig_cells:
            closure_cells.append(orig_cells[name])
        elif name in helpers:
            closure_cells.append(types.CellType(helpers[name]))
        else:
            raise WebComPyComponentException(
                f"Unable to bind free variable '{name}' while reconstructing '{fn.__qualname__}'."
            )

    rebuilt = types.FunctionType(
        transformed_code,
        fn.__globals__,
        fn.__name__,
        fn.__defaults__,
        tuple(closure_cells) if closure_cells else None,
    )
    rebuilt.__kwdefaults__ = dict(fn.__kwdefaults__) if fn.__kwdefaults__ is not None else None
    rebuilt.__annotations__ = dict(fn.__annotations__)
    rebuilt.__qualname__ = fn.__qualname__
    rebuilt.__module__ = fn.__module__
    rebuilt.__doc__ = fn.__doc__
    rebuilt.__dict__.update(fn.__dict__)
    if hasattr(fn, "__type_params__"):
        rebuilt.__type_params__ = fn.__type_params__
    return rebuilt


def _is_reactive_view_name(expr: ast.expr) -> bool:
    return isinstance(expr, ast.Name) and expr.id == "reactive_view"


def _is_reactive_view_call(expr: ast.expr) -> bool:
    return isinstance(expr, ast.Call) and _is_reactive_view_name(expr.func) and not expr.args and not expr.keywords


def _context_expr_references_reactive_view(expr: ast.expr) -> bool:
    if _is_reactive_view_name(expr):
        return True
    return isinstance(expr, ast.Call) and _is_reactive_view_name(expr.func)


def _with_references_reactive_view(stmt: ast.stmt) -> bool:
    if not isinstance(stmt, (ast.With, ast.AsyncWith)):
        return False
    return any(_context_expr_references_reactive_view(item.context_expr) for item in stmt.items)


def _validate_expr(node: ast.AST, filename: str) -> None:
    if isinstance(node, ast.Lambda):
        for default in node.args.defaults:
            _validate_expr(default, filename)
        for kw_default in node.args.kw_defaults:
            if kw_default is not None:
                _validate_expr(kw_default, filename)
        return
    if isinstance(node, ast.NamedExpr):
        raise _view_error("Walrus operator (':=') is not allowed inside reactive_view.", filename, node.lineno)
    if isinstance(node, ast.Await):
        raise _view_error(
            "'await' expression is not allowed inside reactive_view; await before the block.",
            filename,
            node.lineno,
        )
    if isinstance(node, (ast.Yield, ast.YieldFrom)):
        raise _view_error("'yield' expression is not allowed inside reactive_view.", filename, node.lineno)
    if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
        for gen in node.generators:
            if gen.is_async:
                raise _view_error(
                    "Async comprehension is not allowed inside reactive_view.",
                    filename,
                    node.lineno,
                )
    for child in ast.iter_child_nodes(node):
        _validate_expr(child, filename)


def _raise_disallowed_stmt(stmt: ast.stmt, filename: str) -> None:
    if isinstance(stmt, (ast.With, ast.AsyncWith)):
        if _with_references_reactive_view(stmt):
            raise _view_error("Nested 'with reactive_view' block is not allowed.", filename, stmt.lineno)
        raise _view_error("'with' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, ast.For):
        raise _view_error(
            "'for' loop statement is not allowed inside reactive_view; use a list comprehension instead.",
            filename,
            stmt.lineno,
        )
    if isinstance(stmt, ast.AsyncFor):
        raise _view_error("'async for' loop statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, ast.While):
        raise _view_error("'while' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, (ast.Try, ast.TryStar)):
        raise _view_error("'try' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
        raise _view_error("Nested 'def' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, ast.ClassDef):
        raise _view_error("Nested 'class' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, (ast.Import, ast.ImportFrom)):
        raise _view_error("'import' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, ast.Delete):
        raise _view_error("'del' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, ast.Global):
        raise _view_error("'global' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, ast.Nonlocal):
        raise _view_error("'nonlocal' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, ast.Raise):
        raise _view_error("'raise' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, ast.Assert):
        raise _view_error("'assert' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, ast.Match):
        raise _view_error("'match' statement is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, ast.AugAssign):
        raise _view_error("Augmented assignment is not allowed inside reactive_view.", filename, stmt.lineno)
    if isinstance(stmt, ast.Expr):
        raise _view_error("Standalone expression statement is not allowed inside reactive_view.", filename, stmt.lineno)
    raise _view_error(f"Statement '{type(stmt).__name__}' is not allowed inside reactive_view.", filename, stmt.lineno)


def _validate_single_name_assign(
    stmt: ast.Assign | ast.AnnAssign,
    filename: str,
    *,
    forbidden_handle: str | None = None,
) -> None:
    if isinstance(stmt, ast.Assign):
        if len(stmt.targets) != 1:
            raise _view_error(
                "Only single-name assignment is allowed inside reactive_view.",
                filename,
                stmt.lineno,
            )
        target = stmt.targets[0]
        if isinstance(target, ast.Attribute):
            raise _view_error(
                "Attribute assignment is not allowed inside reactive_view.",
                filename,
                stmt.lineno,
            )
        if isinstance(target, ast.Subscript):
            raise _view_error(
                "Subscript assignment is not allowed inside reactive_view.",
                filename,
                stmt.lineno,
            )
        if not isinstance(target, ast.Name):
            raise _view_error(
                "Only single-name assignment is allowed inside reactive_view.",
                filename,
                stmt.lineno,
            )
        target_name = target.id
        _validate_expr(stmt.value, filename)
    else:
        if not stmt.simple or stmt.value is None:
            raise _view_error(
                "Only single-name assignment with a value is allowed inside reactive_view.",
                filename,
                stmt.lineno,
            )
        if isinstance(stmt.target, ast.Attribute):
            raise _view_error(
                "Attribute assignment is not allowed inside reactive_view.",
                filename,
                stmt.lineno,
            )
        if isinstance(stmt.target, ast.Subscript):
            raise _view_error(
                "Subscript assignment is not allowed inside reactive_view.",
                filename,
                stmt.lineno,
            )
        if not isinstance(stmt.target, ast.Name):
            raise _view_error(
                "Only single-name assignment is allowed inside reactive_view.",
                filename,
                stmt.lineno,
            )
        target_name = stmt.target.id
        _validate_expr(stmt.value, filename)

    if forbidden_handle is not None and target_name == forbidden_handle:
        raise _view_error(
            f"Cannot reassign handle variable '{forbidden_handle}' inside reactive_view block.",
            filename,
            stmt.lineno,
        )


def _validate_return_stmts(stmts: list[ast.stmt], filename: str) -> bool:
    terminated = False
    for stmt in stmts:
        if terminated:
            raise _view_error(
                "Unreachable statement after 'return' inside reactive_view.",
                filename,
                stmt.lineno,
            )
        if isinstance(stmt, ast.Pass):
            continue
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            _validate_single_name_assign(stmt, filename)
            continue
        if isinstance(stmt, ast.Return):
            if stmt.value is not None:
                _validate_expr(stmt.value, filename)
            terminated = True
            continue
        if isinstance(stmt, ast.If):
            _validate_expr(stmt.test, filename)
            body_term = _validate_return_stmts(stmt.body, filename)
            else_term = _validate_return_stmts(stmt.orelse, filename) if stmt.orelse else False
            terminated = body_term and else_term
            continue
        _raise_disallowed_stmt(stmt, filename)
    return terminated


def _is_handle_set_stmt(stmt: ast.stmt, handle: str) -> bool:
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Call)
        and isinstance(stmt.value.func, ast.Attribute)
        and isinstance(stmt.value.func.value, ast.Name)
        and stmt.value.func.value.id == handle
        and stmt.value.func.attr == "set"
    )


def _validate_handle_stmts(
    stmts: list[ast.stmt],
    handle: str,
    filename: str,
    prior_counts: set[int],
) -> set[int]:
    counts = set(prior_counts)
    for stmt in stmts:
        if _is_handle_set_stmt(stmt, handle):
            assert isinstance(stmt, ast.Expr)
            assert isinstance(stmt.value, ast.Call)
            call = stmt.value
            if len(call.args) != 1 or call.keywords:
                raise _view_error(
                    f"'{handle}.set(...)' requires exactly one positional argument.",
                    filename,
                    stmt.lineno,
                )
            if any(c >= 1 for c in counts):
                raise _view_error(
                    f"Duplicate '{handle}.set(...)' call on the same control-flow path.",
                    filename,
                    stmt.lineno,
                )
            _validate_expr(call.args[0], filename)
            counts = {c + 1 for c in counts}
            continue
        if isinstance(stmt, ast.Pass):
            continue
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            _validate_single_name_assign(stmt, filename, forbidden_handle=handle)
            continue
        if isinstance(stmt, ast.Return):
            raise _view_error(
                f"'return' statement is not allowed inside handle-mode reactive_view; use '{handle}.set(...)'.",
                filename,
                stmt.lineno,
            )
        if isinstance(stmt, ast.If):
            _validate_expr(stmt.test, filename)
            then_counts = _validate_handle_stmts(stmt.body, handle, filename, counts)
            else_counts = _validate_handle_stmts(stmt.orelse, handle, filename, counts) if stmt.orelse else set(counts)
            counts = then_counts | else_counts
            continue
        _raise_disallowed_stmt(stmt, filename)
    return counts


def _scan_nested_setup_with(stmts: list[ast.stmt], filename: str) -> None:
    for stmt in stmts:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if _with_references_reactive_view(stmt):
            raise _view_error(
                "'with reactive_view' block cannot appear inside setup control flow.",
                filename,
                stmt.lineno,
            )
        for child in ast.iter_child_nodes(stmt):
            if isinstance(child, ast.stmt):
                _scan_nested_setup_with([child], filename)


def _validate_and_unwrap_placeholder(
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef,
    filename: str,
    *,
    allow_blockless: bool,
) -> bool:
    found_block = False
    new_body: list[ast.stmt] = []
    last_idx = len(fn_node.body) - 1

    for idx, stmt in enumerate(fn_node.body):
        if _with_references_reactive_view(stmt):
            found_block = True
            if isinstance(stmt, ast.AsyncWith):
                raise _view_error("'async with reactive_view' is not supported.", filename, stmt.lineno)
            assert isinstance(stmt, ast.With)
            if len(stmt.items) != 1:
                raise _view_error(
                    "'with reactive_view' cannot be combined with other context managers.",
                    filename,
                    stmt.lineno,
                )
            item = stmt.items[0]
            if _is_reactive_view_name(item.context_expr):
                if item.optional_vars is not None:
                    raise _view_error(
                        "'with reactive_view:' does not accept an 'as' target; use 'with reactive_view() as handle:'.",
                        filename,
                        stmt.lineno,
                    )
                if idx != last_idx:
                    raise _view_error(
                        "'with reactive_view:' must be the final statement of the function.",
                        filename,
                        stmt.lineno,
                    )
                terminated = _validate_return_stmts(stmt.body, filename)
                if not terminated:
                    raise _view_error(
                        "Return-mode 'with reactive_view:' block must end with 'return' on every path.",
                        filename,
                        stmt.lineno,
                    )
                new_body.extend(stmt.body)
            elif _is_reactive_view_call(item.context_expr):
                if item.optional_vars is None:
                    raise _view_error(
                        "'with reactive_view()' requires an 'as handle' target.",
                        filename,
                        stmt.lineno,
                    )
                if not isinstance(item.optional_vars, ast.Name):
                    raise _view_error(
                        "'with reactive_view() as handle:' requires a single variable name handle target.",
                        filename,
                        stmt.lineno,
                    )
                handle = item.optional_vars.id
                counts = _validate_handle_stmts(stmt.body, handle, filename, {0})
                if 0 in counts:
                    raise _view_error(
                        f"Handle-mode reactive_view block must call '{handle}.set(...)' on every path.",
                        filename,
                        stmt.lineno,
                    )
                new_body.extend(stmt.body)
            else:
                raise _view_error(
                    "Invalid 'reactive_view' context expression; use 'with reactive_view:' or 'with reactive_view() as handle:'.",
                    filename,
                    stmt.lineno,
                )
        else:
            if not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                for child in ast.iter_child_nodes(stmt):
                    if isinstance(child, ast.stmt):
                        _scan_nested_setup_with([child], filename)
            new_body.append(stmt)

    if not found_block:
        if not allow_blockless:
            return False
        terminated = _validate_return_stmts(fn_node.body, filename)
        if not terminated:
            raise _view_error(
                "Standalone '@reactive_view' helper must end with 'return' on every path.",
                filename,
                fn_node.lineno,
            )
        return True

    fn_node.body = new_body
    return True


def transform_function_ast(
    fn: Callable[..., Any],
    *,
    allow_blockless: bool = False,
) -> Callable[..., Any]:
    """Transform ``with reactive_view:`` blocks or a standalone helper body.

    Args:
        fn: Function to inspect and transform.
        allow_blockless: When ``True``, treat the entire function body as a
            return-mode block when no ``with reactive_view`` block is present.

    Returns:
        A reconstructed function preserving closures, defaults, and globals.

    """
    if not isinstance(fn, FunctionType):
        return fn

    helpers = _get_runtime_helpers()
    cached = _COMPILED_VIEW_CACHE.get(fn.__code__)
    if cached is not None:
        if cached is _NO_CHANGE_SENTINEL:
            if not allow_blockless:
                return fn
        else:
            return _rebuild_function(fn, cached, helpers)

    fn_node = _load_function_ast(fn)
    changed = _validate_and_unwrap_placeholder(
        fn_node,
        fn.__code__.co_filename,
        allow_blockless=allow_blockless,
    )
    if not changed:
        _COMPILED_VIEW_CACHE[fn.__code__] = _NO_CHANGE_SENTINEL
        return fn

    transformed_code = _compile_transformed_code(fn, fn_node, tuple(helpers.keys()))
    _COMPILED_VIEW_CACHE[fn.__code__] = transformed_code
    return _rebuild_function(fn, transformed_code, helpers)


def maybe_transform_component_def(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Transform a component setup function only if it references ``reactive_view``.

    Args:
        fn: Component setup callable decorated by ``@define_component()``.

    Returns:
        The original callable when ``reactive_view`` is absent from its code
        objects, or the transformed function otherwise.

    """
    if not isinstance(fn, FunctionType) or not _code_references_name(fn.__code__, "reactive_view"):
        return fn
    return transform_function_ast(fn, allow_blockless=False)
