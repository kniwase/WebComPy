"""Runtime dependency-probing helpers for transformed reactive_view blocks."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def _wc_expr(thunk: Callable[[], Any]) -> Any:
    raise NotImplementedError("_wc_expr is not implemented yet.")


def _wc_call(
    callee: Any,
    pos_args_fn: Callable[[], tuple[Any, ...]],
    kw_specs: list[tuple[str, bool, Callable[[], Any]]],
    raw_kwargs_fn: Callable[[], dict[str, Any]],
) -> Any:
    raise NotImplementedError("_wc_call is not implemented yet.")


def _wc_call_assign(
    callee: Any,
    pos_args_fn: Callable[[], tuple[Any, ...]],
    kw_specs: list[tuple[str, bool, Callable[[], Any]]],
    raw_kwargs_fn: Callable[[], dict[str, Any]],
) -> Any:
    raise NotImplementedError("_wc_call_assign is not implemented yet.")


def _wc_sub(
    target_thunk: Callable[[], Any],
    raw_slice_thunk: Callable[[], Any],
    children_thunk: Callable[[], Any],
) -> Any:
    raise NotImplementedError("_wc_sub is not implemented yet.")


def _wc_sub_assign(
    target_thunk: Callable[[], Any],
    raw_slice_thunk: Callable[[], Any],
    children_thunk: Callable[[], Any],
) -> Any:
    raise NotImplementedError("_wc_sub_assign is not implemented yet.")
