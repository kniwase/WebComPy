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
        node_any: Any = node
        end_lineno = getattr(src, "end_lineno", None)
        node_any.end_lineno = max(lineno, end_lineno or lineno)
        end_col = getattr(src, "end_col_offset", None)
        if end_col is not None:
            node_any.end_col_offset = end_col
    return node


def _view_error(message: str, filename: str, lineno: int) -> Exception:
    from webcompy.components._libs import WebComPyComponentException

    return WebComPyComponentException(f"{filename}:{lineno}: {message}")


def _code_references_name(code: CodeType, name: str) -> bool:
    if name in code.co_names or name in code.co_freevars or name in code.co_varnames:
        return True
    return any(isinstance(const, CodeType) and _code_references_name(const, name) for const in code.co_consts)


def _get_runtime_helpers() -> dict[str, Any]:
    from webcompy.reactive_view import _runtime

    return {
        "_wc_expr": _runtime._wc_expr,
        "_wc_call": _runtime._wc_call,
        "_wc_call_assign": _runtime._wc_call_assign,
        "_wc_sub": _runtime._wc_sub,
        "_wc_sub_assign": _runtime._wc_sub_assign,
        "_wc_norm": _runtime._wc_norm,
        "_wc_slot": _runtime._wc_slot,
        "_wc_switch": _runtime._wc_switch,
        "_wc_repeat_list": _runtime._wc_repeat_list,
        "_wc_repeat_dict": _runtime._wc_repeat_dict,
        "_wc_repeat_computed": _runtime._wc_repeat_computed,
    }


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


_EXEMPT_ELEMENT_KWARGS = frozenset({"bind", "ref", "key", "preserve_children"})


def _make_lambda(body: ast.expr, src: ast.AST, params: list[str] | None = None) -> ast.Lambda:
    args = ast.arguments(
        posonlyargs=[],
        args=[_loc(ast.arg(arg=p), src) for p in (params or [])],
        kwonlyargs=[],
        kw_defaults=[],
        defaults=[],
    )
    return _loc(ast.Lambda(args=args, body=body), src)


def _make_call(func_name: str, args: list[ast.expr], src: ast.AST) -> ast.Call:
    func = _loc(ast.Name(id=func_name, ctx=ast.Load()), src)
    return _loc(ast.Call(func=func, args=args, keywords=[]), src)


def _is_constant_literal(expr: ast.expr) -> bool:
    if isinstance(expr, ast.Constant):
        return True
    return (
        isinstance(expr, ast.UnaryOp)
        and isinstance(expr.op, (ast.UAdd, ast.USub))
        and isinstance(expr.operand, ast.Constant)
        and isinstance(expr.operand.value, (int, float))
    )


def _is_exempt_element_kwarg(name: str) -> bool:
    return name in _EXEMPT_ELEMENT_KWARGS or (name.startswith("on_") and len(name) > 3)


def _wrap_probe_expr(expr: ast.expr) -> ast.expr:
    return _make_call("_wc_expr", [_make_lambda(expr, expr)], expr)


def _transform_elem_attr_value(kw_name: str, expr: ast.expr) -> ast.expr:
    if _is_exempt_element_kwarg(kw_name) or _is_constant_literal(expr) or isinstance(expr, ast.Lambda):
        return expr
    if kw_name in ("cls", "class_", "style", "attrs") and isinstance(expr, ast.Dict):
        new_values: list[ast.expr] = []
        for key, val in zip(expr.keys, expr.values, strict=True):
            if key is None or _is_constant_literal(val) or isinstance(val, ast.Lambda):
                new_values.append(val)
            else:
                new_values.append(_wrap_probe_expr(val))
        return _loc(ast.Dict(keys=list(expr.keys), values=new_values), expr)
    if kw_name in ("cls", "class_") and isinstance(expr, (ast.List, ast.Tuple)):
        elts = [
            item if _is_constant_literal(item) or isinstance(item, ast.Lambda) else _wrap_probe_expr(item)
            for item in expr.elts
        ]
        if isinstance(expr, ast.List):
            return _loc(ast.List(elts=elts, ctx=ast.Load()), expr)
        return _loc(ast.Tuple(elts=elts, ctx=ast.Load()), expr)
    return _wrap_probe_expr(expr)


def _build_kwargs_dict_ast(keywords: list[ast.keyword], src: ast.AST, *, classify_elem: bool) -> ast.Dict:
    keys: list[ast.expr | None] = []
    values: list[ast.expr] = []
    for kw in keywords:
        if kw.arg is None:
            keys.append(None)
            values.append(kw.value)
        else:
            keys.append(_loc(ast.Constant(value=kw.arg), kw))
            values.append(_transform_elem_attr_value(kw.arg, kw.value) if classify_elem else kw.value)
    return _loc(ast.Dict(keys=keys, values=values), src)


def _transform_call(call: ast.Call, *, assign_rhs: bool = False) -> ast.expr:
    callee_fn = _make_lambda(call.func, call.func)
    pos_tuple = _loc(ast.Tuple(elts=list(call.args), ctx=ast.Load()), call)
    pos_fn = _make_lambda(pos_tuple, call)
    elem_kw_fn = _make_lambda(_build_kwargs_dict_ast(call.keywords, call, classify_elem=True), call)
    raw_kw_fn = _make_lambda(_build_kwargs_dict_ast(call.keywords, call, classify_elem=False), call)
    helper_name = "_wc_call_assign" if assign_rhs else "_wc_call"
    return _make_call(helper_name, [callee_fn, pos_fn, elem_kw_fn, raw_kw_fn], call)


def _slice_has_ast_slice(slice_expr: ast.expr) -> bool:
    if isinstance(slice_expr, ast.Slice):
        return True
    return isinstance(slice_expr, ast.Tuple) and any(isinstance(e, ast.Slice) for e in slice_expr.elts)


def _transform_children_slice(slice_expr: ast.expr) -> ast.expr:
    if isinstance(slice_expr, ast.Tuple):
        return _loc(ast.Tuple(elts=[_transform_view_expr(e) for e in slice_expr.elts], ctx=ast.Load()), slice_expr)
    return _transform_view_expr(slice_expr)


def _transform_subscript(sub: ast.Subscript, *, assign_rhs: bool = False) -> ast.expr:
    if _slice_has_ast_slice(sub.slice):
        return sub if assign_rhs else _wrap_probe_expr(sub)
    if isinstance(sub.value, ast.Call):
        target_expr = _transform_call(sub.value, assign_rhs=True)
    elif isinstance(sub.value, ast.Subscript):
        target_expr = _transform_subscript(sub.value, assign_rhs=True)
    else:
        target_expr = sub.value
    target_thunk = _make_lambda(target_expr, sub.value)
    raw_slice_thunk = _make_lambda(sub.slice, sub.slice)
    children_thunk = _make_lambda(_transform_children_slice(sub.slice), sub.slice)
    helper_name = "_wc_sub_assign" if assign_rhs else "_wc_sub"
    return _make_call(helper_name, [target_thunk, raw_slice_thunk, children_thunk], sub)


def _transform_view_expr(expr: ast.expr) -> ast.expr:
    if _is_constant_literal(expr) or isinstance(expr, ast.Lambda):
        return expr
    if isinstance(expr, ast.Call):
        return _transform_call(expr, assign_rhs=False)
    if isinstance(expr, ast.Subscript):
        return _transform_subscript(expr, assign_rhs=False)
    if isinstance(expr, ast.List):
        return _loc(ast.List(elts=[_transform_view_expr(e) for e in expr.elts], ctx=ast.Load()), expr)
    if isinstance(expr, ast.Tuple):
        return _loc(ast.Tuple(elts=[_transform_view_expr(e) for e in expr.elts], ctx=ast.Load()), expr)
    if isinstance(expr, ast.IfExp):
        pair = _loc(
            ast.Tuple(
                elts=[_make_lambda(expr.test, expr.test), _make_lambda(_transform_view_expr(expr.body), expr.body)],
                ctx=ast.Load(),
            ),
            expr,
        )
        cases = _loc(ast.List(elts=[pair], ctx=ast.Load()), expr)
        default_fn = _make_lambda(_transform_view_expr(expr.orelse), expr.orelse)
        return _make_call("_wc_switch", [cases, default_fn], expr)
    if isinstance(expr, ast.ListComp):
        return _transform_listcomp(expr)
    return _wrap_probe_expr(expr)


def _extract_root_key(elt: ast.expr) -> tuple[ast.expr, ast.expr | None]:
    copied = copy.deepcopy(elt)
    target_call: ast.Call | None = None
    if isinstance(copied, ast.Call):
        target_call = copied
    elif isinstance(copied, ast.Subscript) and isinstance(copied.value, ast.Call):
        target_call = copied.value
    if target_call is None:
        return copied, None
    key_expr: ast.expr | None = None
    remaining_kws: list[ast.keyword] = []
    for kw in target_call.keywords:
        if kw.arg == "key" and key_expr is None:
            key_expr = kw.value
        else:
            remaining_kws.append(kw)
    if key_expr is None:
        return copied, None
    target_call.keywords = remaining_kws
    return copied, key_expr


def _is_dict_items_call(expr: ast.expr) -> ast.expr | None:
    if (
        isinstance(expr, ast.Call)
        and isinstance(expr.func, ast.Attribute)
        and expr.func.attr == "items"
        and not expr.args
        and not expr.keywords
    ):
        return expr.func.value
    return None


def _extract_bound_names(generators: list[ast.comprehension]) -> list[str]:
    names: list[str] = []

    def _visit_target(target: ast.expr) -> None:
        if isinstance(target, ast.Name):
            if target.id not in names:
                names.append(target.id)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for elt in target.elts:
                _visit_target(elt)
        elif isinstance(target, ast.Starred):
            _visit_target(target.value)

    for gen in generators:
        _visit_target(gen.target)
    return names


def _transform_listcomp(comp: ast.ListComp) -> ast.expr:
    body_no_key, key_expr = _extract_root_key(comp.elt)
    transformed_body = _transform_view_expr(body_no_key)
    if len(comp.generators) == 1 and not comp.generators[0].ifs:
        gen = comp.generators[0]
        if (
            isinstance(gen.target, (ast.Tuple, ast.List))
            and len(gen.target.elts) == 2
            and isinstance(gen.target.elts[0], ast.Name)
            and isinstance(gen.target.elts[1], ast.Name)
        ):
            mapping = _is_dict_items_call(gen.iter)
            k_name = gen.target.elts[0].id
            v_name = gen.target.elts[1].id
            if mapping is not None and (key_expr is None or (isinstance(key_expr, ast.Name) and key_expr.id == k_name)):
                return _make_call(
                    "_wc_repeat_dict",
                    [
                        _make_lambda(mapping, mapping),
                        _make_lambda(transformed_body, comp, [k_name, v_name]),
                        _loc(ast.Constant(value=key_expr is not None), comp),
                    ],
                    comp,
                )
        if isinstance(gen.target, ast.Name):
            item_name = gen.target.id
            key_fn_ast: ast.expr = (
                _make_lambda(key_expr, key_expr, [item_name])
                if key_expr is not None
                else _loc(ast.Constant(value=None), comp)
            )
            return _make_call(
                "_wc_repeat_list",
                [_make_lambda(gen.iter, gen.iter), _make_lambda(transformed_body, comp, [item_name]), key_fn_ast],
                comp,
            )

    bound = _extract_bound_names(comp.generators)
    row_tuple = _loc(
        ast.Tuple(elts=[_loc(ast.Name(id=n, ctx=ast.Load()), comp) for n in bound], ctx=ast.Load()),
        comp,
    )
    items_comp = _loc(ast.ListComp(elt=row_tuple, generators=list(comp.generators)), comp)
    items_thunk = _make_lambda(items_comp, comp)
    body_fn = _make_lambda(transformed_body, comp, bound)
    key_fn_general: ast.expr = (
        _make_lambda(key_expr, key_expr, bound) if key_expr is not None else _loc(ast.Constant(value=None), comp)
    )
    return _make_call("_wc_repeat_computed", [items_thunk, body_fn, key_fn_general], comp)


def _transform_assign_rhs(expr: ast.expr) -> ast.expr:
    if isinstance(expr, ast.Call):
        return _transform_call(expr, assign_rhs=True)
    if isinstance(expr, ast.Subscript):
        return _transform_subscript(expr, assign_rhs=True)
    if isinstance(expr, ast.List):
        return _loc(ast.List(elts=[_transform_assign_rhs(e) for e in expr.elts], ctx=ast.Load()), expr)
    if isinstance(expr, ast.Tuple):
        return _loc(ast.Tuple(elts=[_transform_assign_rhs(e) for e in expr.elts], ctx=ast.Load()), expr)
    return expr


class _BlockTransformer:
    def __init__(self) -> None:
        self._counter = 0

    def _fresh_name(self, prefix: str) -> str:
        name = f"{prefix}_{self._counter}"
        self._counter += 1
        return name

    def _make_helper_def(self, name: str, body: list[ast.stmt], src: ast.AST) -> ast.FunctionDef:
        lineno = getattr(src, "lineno", 1)
        end_lineno = max(lineno, getattr(src, "end_lineno", None) or lineno)
        if not body:
            body = [_loc(ast.Return(value=_loc(ast.Constant(value=None), src)), src)]
        fn_def = ast.FunctionDef(
            name=name,
            args=ast.arguments(posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[]),
            body=body,
            decorator_list=[],
            returns=None,
            type_comment=None,
            type_params=[],
            lineno=lineno,
            col_offset=getattr(src, "col_offset", 0),
            end_lineno=end_lineno,
            end_col_offset=getattr(src, "end_col_offset", 0) or 0,
        )
        return fn_def

    def desugar_stmts(
        self,
        stmts: list[ast.stmt],
        continuation: list[ast.stmt],
        *,
        mode: str,
        handle: str | None,
    ) -> list[ast.stmt]:
        out: list[ast.stmt] = []
        for idx, stmt in enumerate(stmts):
            if isinstance(stmt, ast.Pass):
                continue
            if isinstance(stmt, ast.Assign):
                out.append(_loc(ast.Assign(targets=list(stmt.targets), value=_transform_assign_rhs(stmt.value)), stmt))
                continue
            if isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
                out.append(_loc(ast.Assign(targets=[stmt.target], value=_transform_assign_rhs(stmt.value)), stmt))
                continue
            if mode == "return" and isinstance(stmt, ast.Return):
                if stmt.value is None:
                    out.append(_loc(ast.Return(value=_loc(ast.Constant(value=None), stmt)), stmt))
                else:
                    norm_call = _make_call("_wc_norm", [_transform_view_expr(stmt.value)], stmt)
                    out.append(_loc(ast.Return(value=norm_call), stmt))
                return out
            if mode == "handle" and handle is not None and _is_handle_set_stmt(stmt, handle):
                assert isinstance(stmt, ast.Expr)
                assert isinstance(stmt.value, ast.Call)
                norm_call = _make_call("_wc_norm", [_transform_view_expr(stmt.value.args[0])], stmt)
                out.append(_loc(ast.Return(value=norm_call), stmt))
                return out
            if isinstance(stmt, ast.If):
                remaining = stmts[idx + 1 :] + continuation
                branches: list[tuple[ast.expr, list[ast.stmt], ast.AST]] = []
                cur: ast.If = stmt
                else_body: list[ast.stmt] = []
                while True:
                    branches.append((cur.test, cur.body, cur))
                    if len(cur.orelse) == 1 and isinstance(cur.orelse[0], ast.If):
                        cur = cur.orelse[0]
                    else:
                        else_body = cur.orelse
                        break

                case_elts: list[ast.expr] = []
                for cond, br_body, br_src in branches:
                    br_name = self._fresh_name("_wc_br")
                    br_stmts = self.desugar_stmts(
                        copy.deepcopy(br_body),
                        copy.deepcopy(remaining),
                        mode=mode,
                        handle=handle,
                    )
                    out.append(self._make_helper_def(br_name, br_stmts, br_src))
                    case_elts.append(
                        _loc(
                            ast.Tuple(
                                elts=[_make_lambda(cond, cond), _loc(ast.Name(id=br_name, ctx=ast.Load()), br_src)],
                                ctx=ast.Load(),
                            ),
                            br_src,
                        )
                    )

                default_name = self._fresh_name("_wc_br")
                default_stmts = self.desugar_stmts(
                    copy.deepcopy(else_body),
                    copy.deepcopy(remaining),
                    mode=mode,
                    handle=handle,
                )
                out.append(self._make_helper_def(default_name, default_stmts, stmt))
                cases_list = _loc(ast.List(elts=case_elts, ctx=ast.Load()), stmt)
                switch_call = _make_call(
                    "_wc_switch",
                    [cases_list, _loc(ast.Name(id=default_name, ctx=ast.Load()), stmt)],
                    stmt,
                )
                out.append(_loc(ast.Return(value=switch_call), stmt))
                return out

        if continuation:
            out.extend(self.desugar_stmts(continuation, [], mode=mode, handle=handle))
        return out

    def build_handle_stmts(self, body: list[ast.stmt], handle: str, src: ast.AST) -> list[ast.stmt]:
        fn_name = self._fresh_name("_wc_slot_fn")
        fn_body = self.desugar_stmts(body, [], mode="handle", handle=handle)
        fn_def = self._make_helper_def(fn_name, fn_body, src)
        call_slot_fn = _make_call(fn_name, [], src)
        slot_call = _make_call("_wc_slot", [call_slot_fn], src)
        assign_handle = _loc(
            ast.Assign(
                targets=[_loc(ast.Name(id=handle, ctx=ast.Store()), src)],
                value=slot_call,
            ),
            src,
        )
        return [fn_def, assign_handle]


def _validate_and_unwrap_placeholder(
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef,
    filename: str,
    *,
    allow_blockless: bool,
) -> bool:
    found_block = False
    new_body: list[ast.stmt] = []
    last_idx = len(fn_node.body) - 1
    transformer = _BlockTransformer()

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
                new_body.extend(transformer.desugar_stmts(stmt.body, [], mode="return", handle=None))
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
                new_body.extend(transformer.build_handle_stmts(stmt.body, handle, stmt))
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
        fn_node.body = transformer.desugar_stmts(fn_node.body, [], mode="return", handle=None)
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
