"""Conditional branch selection element driven by reactive cases."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from inspect import iscoroutinefunction
from operator import truth
from typing import Any, TypeAlias, cast

from webcompy.di import inject
from webcompy.elements.typealias._element_property import ElementChildren
from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._dynamic import (
    DynamicElement,
    _patch_children,
    _position_element_nodes,
    _run_refresh_sync,
    _subtree_has_async_setup,
)
from webcompy.exception import WebComPyException
from webcompy.ports._keys import HOST_PORT_KEY
from webcompy.signal import SignalBase
from webcompy.signal._computed import _claim_owned_computed

NodeGenerator: TypeAlias = Callable[[], ElementChildren]
SwitchCasesSignal: TypeAlias = Sequence[tuple[Any, NodeGenerator]]
SwitchCasesSignalList: TypeAlias = SignalBase[Sequence[tuple[Any, NodeGenerator]]]
SwitchCases: TypeAlias = SwitchCasesSignal | SwitchCasesSignalList
"""Case list: a static ``(condition, generator)`` list or a reactive signal of it."""


class SwitchElement(DynamicElement):
    """Element rendering the first case whose condition is truthy.

    Conditions may be reactive values or plain values; when any signals
    change, the first matching branch re-renders, patching reused DOM nodes
    and swapping the rest.

    Args:
        cases: Static list of ``(condition, generator)`` pairs, or a
            reactive signal providing it.
        default: Generator rendered when no case condition is truthy.

    """

    _rendered_idx: int | None

    def __init__(
        self,
        cases: SwitchCases,
        default: NodeGenerator | None,
    ) -> None:
        self._cases = cases
        self._default = default
        self._signal_activated = False
        self._rendered_idx = None
        if isinstance(cases, SignalBase):
            _claim_owned_computed(self, "_cases", cases)
        else:
            for idx, (cond, _) in enumerate(cases):
                _claim_owned_computed(self, f"_cond_{idx}", cond)
        super().__init__()

    def _select_generator(self) -> tuple[int, Callable[[], ElementChildren]]:
        cases = self._cases.value if isinstance(self._cases, SignalBase) else self._cases
        for idx, (cond, generator) in enumerate(cast("list[tuple[SignalBase[Any] | Any, NodeGenerator]]", cases)):
            if truth(cond.value if isinstance(cond, SignalBase) else cond):
                return (idx, generator)
        if self._default:
            return (-1, self._default)
        else:
            return (-1, lambda: None)

    def _generate_children(self, generator: NodeGenerator) -> list[ElementAbstract]:
        ele = self._create_child_element(self._parent, None, generator())
        return [ele] if ele is not None else []

    def _hydrate_node(self):
        if not self._children:
            branch_idx, generator = self._select_generator()
            self._rendered_idx = branch_idx
            self._children = self._generate_children(generator)
        super()._hydrate_node()

    async def _render(self):
        has_async = bool(self._children) and _subtree_has_async_setup(self)
        if self._children and all(child._mounted is None for child in self._children):
            self._cancel_pending_render_tasks()
            self._sync_remote_teleport_target()
            parent_node = self._parent._get_node()
            idx = self._node_idx
            for child in self._children:
                child._node_idx = idx
                await child._render()
                idx += child._node_count
            _position_element_nodes(self, parent_node, self._node_idx)
        else:
            await self._refresh()
        if not self._signal_activated:
            self._signal_activated = True
            callback = self._refresh if has_async else self._refresh_sync
            if isinstance(self._cases, SignalBase):
                self._add_callback_node(self._cases.on_after_updating(callback))
            else:
                for cond, _ in self._cases:
                    if isinstance(cond, SignalBase):
                        self._add_callback_node(cond.on_after_updating(callback))

    def _refresh_sync(self, *args: Any):
        _run_refresh_sync(self._refresh, *args)

    async def _refresh(self, *args: Any):
        try:
            branch_idx, generator = self._select_generator()
            if branch_idx == self._rendered_idx:
                if self._children and all(child._mounted is None for child in self._children):
                    self._cancel_pending_render_tasks()
                    self._sync_remote_teleport_target()
                    parent_node = self._parent._get_node()
                    idx = self._node_idx
                    for child in self._children:
                        child._node_idx = idx
                        await child._render()
                        idx += child._node_count
                    _position_element_nodes(self, parent_node, self._node_idx)
                return
            self._cancel_pending_render_tasks()
            parent_node = self._parent._get_node()
            if not parent_node:
                raise WebComPyException(f"'{self.__class__.__name__}' does not have its parent.")
            self._sync_remote_teleport_target()
            self._rendered_idx = branch_idx
            new_children = self._generate_children(generator)
            old_children = self._children
            self._children = _patch_children(old_children, new_children, self._node_idx)
            should_defer = self._signal_activated
            if should_defer:
                from webcompy.components._component import end_defer_after_rendering, start_defer_after_rendering

                start_defer_after_rendering()
            try:
                idx = self._node_idx
                for child in self._children:
                    child._node_idx = idx
                    await child._render()
                    idx += child._node_count
            except Exception:
                if should_defer:
                    end_defer_after_rendering()
                raise
            if should_defer:
                deferred = end_defer_after_rendering()
                for callback in deferred:
                    if iscoroutinefunction(callback):
                        from webcompy.aio._aio import aio_run

                        callback = lambda cb=callback: aio_run(cb())
                    inject(HOST_PORT_KEY).schedule_macro_task(callback)
            _position_element_nodes(self, parent_node, self._node_idx)
            self._parent._re_index_children(False)
        except WebComPyException:
            raise
        except Exception as err:
            from webcompy.elements.types._error_boundary import route_error_deferred

            route_error_deferred(self, err)

    def _on_set_parent(self):
        if not self._signal_activated:
            self._signal_activated = True
            if isinstance(self._cases, SignalBase):
                self._add_callback_node(self._cases.on_after_updating(self._refresh))
            else:
                for cond, _ in self._cases:
                    if isinstance(cond, SignalBase):
                        self._add_callback_node(cond.on_after_updating(self._refresh))
