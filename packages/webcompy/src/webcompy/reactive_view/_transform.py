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
from typing import Any
from weakref import WeakKeyDictionary

_COMPILED_VIEW_CACHE: WeakKeyDictionary[CodeType, CodeType] = WeakKeyDictionary()
_NO_CHANGE_SENTINEL: CodeType = compile("", "<webcompy-reactive-view-noop>", "exec")
_FUTURE_ANNOTATIONS_FLAG: int = __future__.annotations.compiler_flag
_OUTER_NAME = "_wc_outer"
_OUTER_LOCALS_PREFIX = f"{_OUTER_NAME}.<locals>."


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


def _is_bare_reactive_view_with(stmt: ast.stmt) -> bool:
    if not isinstance(stmt, ast.With) or len(stmt.items) != 1:
        return False
    item = stmt.items[0]
    return (
        isinstance(item.context_expr, ast.Name)
        and item.context_expr.id == "reactive_view"
        and item.optional_vars is None
    )


def _unwrap_blocks_placeholder(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    changed = False
    new_body: list[ast.stmt] = []
    for stmt in fn_node.body:
        if _is_bare_reactive_view_with(stmt):
            assert isinstance(stmt, ast.With)
            new_body.extend(stmt.body)
            changed = True
        else:
            new_body.append(stmt)
    if changed:
        fn_node.body = new_body
    return changed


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
    changed = _unwrap_blocks_placeholder(fn_node)
    if not changed and not allow_blockless:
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
