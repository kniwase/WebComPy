"""Childrenless container elements that render descendants in place."""

from __future__ import annotations

import asyncio
from abc import abstractmethod
from collections.abc import Callable, Coroutine
from contextlib import suppress
from typing import Any, cast

from webcompy import logging
from webcompy.di import inject
from webcompy.elements._dom_objs import DOMNode
from webcompy.elements.types._abstract import ElementAbstract, _is_null_dom_node
from webcompy.elements.types._base import (
    ElementWithChildren,
    _normalize_hydration_text_runs,
    _safe_component_id,
)
from webcompy.elements.types._element import ElementBase, _resolve_namespace
from webcompy.elements.types._static import has_unmaterialized_static_children
from webcompy.elements.types._text import TextElement
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import SignalBase
from webcompy.signal._graph import consumer_destroy


def _subtree_has_async_setup(element: ElementAbstract) -> bool:
    from webcompy.components._component import Component

    if has_unmaterialized_static_children(element):
        return False
    if isinstance(element, Component) and element._pending_async_template is not None:
        return True
    if isinstance(element, (ElementWithChildren, Component)):
        for child in element._children:
            if _subtree_has_async_setup(child):
                return True
    return False


def _is_pure_adopted_static_element(child: ElementAbstract) -> bool:
    if not isinstance(child, ElementBase):
        return False
    if not child._mounted or child._static_children is None:
        return False
    if child._event_handlers or child._ref is not None:
        return False
    if getattr(child, "_bind_property_callbacks", None):
        return False
    return not any(isinstance(val, SignalBase) for val in child._attrs.values())


def _subtree_needs_render(element: ElementAbstract) -> bool:
    if isinstance(element, DynamicElement):
        return any(_subtree_needs_render(child) for child in element._children)
    return element._node_cache is None


def _hydration_render(child: ElementAbstract) -> Coroutine[Any, Any, None]:
    async def _run() -> None:
        await child._render()

    return _run()


def _run_refresh_sync(refresh: Callable[..., Coroutine[Any, Any, Any]], *args: Any) -> None:
    from webcompy.utils._environment import IS_BROWSER_MAIN, IS_EMSCRIPTEN

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(refresh(*args))
    else:
        if IS_EMSCRIPTEN or IS_BROWSER_MAIN:
            from webcompy.aio._aio import _log_error, aio_run

            async def _safe_refresh() -> None:
                try:
                    await refresh(*args)
                except Exception as err:
                    _log_error(err)

            aio_run(_safe_refresh())
        else:
            import nest_asyncio2

            if not getattr(loop, "_nest_asyncio_patched", False):
                nest_asyncio2.apply(loop)
                cast("Any", loop)._nest_asyncio_patched = True
            loop.run_until_complete(refresh(*args))


class DynamicElement(ElementWithChildren):
    __parent: ElementWithChildren

    def __init__(self) -> None:
        super().__init__()
        self._children: list[ElementAbstract] = []
        self._pending_render_tasks: list[tuple[ElementAbstract, asyncio.Task[Any]]] = []
        self._hydrated = False
        self._fresh_append_active = False

    @property
    def _node_count(self) -> int:
        return sum(child._node_count for child in self._children)

    @property
    def _is_remote_teleport_target(self) -> bool:
        try:
            parent = self._parent
        except AttributeError:
            return False
        return bool(getattr(parent, "_is_remote_teleport_target", False))

    def _sync_remote_teleport_target(self) -> None:
        if self._is_remote_teleport_target:
            self._parent._sync_remote_teleport_target()

    def _get_node(self) -> DOMNode:
        return self._parent._get_node()

    def _init_node(self) -> DOMNode:
        raise NotImplementedError(f"{type(self).__name__} renders children into its parent and has no own DOM node")

    def _create_node(self) -> DOMNode:
        raise NotImplementedError(f"{type(self).__name__} renders children into its parent and has no own DOM node")

    async def _render(self):
        self._sync_remote_teleport_target()
        parent_node = self._parent._get_node()
        was_hydrated = self._hydrated
        fresh_append = (
            self.__class__.__name__ == "FragmentElement"
            and getattr(self._parent, "_fresh_append_active", False)
            and not was_hydrated
        )
        self._fresh_append_active = fresh_append
        needs_reposition = not fresh_append or was_hydrated
        try:
            idx = self._node_idx
            for child in self._children:
                if (isinstance(child, DynamicElement) and child.__class__.__name__ != "FragmentElement") or getattr(
                    child, "_pending_async_template", None
                ) is not None:
                    self._fresh_append_active = False
                    needs_reposition = True
                    if hasattr(self._parent, "_fresh_append_active"):
                        self._parent._fresh_append_active = False
                child._node_idx = idx
                if child._mounted is None and not was_hydrated:
                    if not child._render_sync():
                        await child._render()
                    if not self._fresh_append_active:
                        needs_reposition = True
                else:
                    self._fresh_append_active = False
                    needs_reposition = True
                idx += child._node_count
        finally:
            self._fresh_append_active = False
        self._hydrated = False
        if needs_reposition:
            _position_element_nodes(self, parent_node, self._node_idx)
        self._parent._re_index_children(False)

    def _cancel_pending_render_tasks(self) -> None:
        for _, task in self._pending_render_tasks:
            if not task.done():
                task.cancel()
        self._pending_render_tasks.clear()

    def _cancel_pending_render_tasks_for(self, child: ElementAbstract) -> None:
        remaining: list[tuple[ElementAbstract, asyncio.Task[Any]]] = []
        for target, task in self._pending_render_tasks:
            if target is child:
                if not task.done():
                    task.cancel()
            else:
                remaining.append((target, task))
        self._pending_render_tasks = remaining

    def _remove_element(self, recursive: bool = True, remove_node: bool = True):
        self._cancel_pending_render_tasks()
        for callback_node in self._callback_nodes:
            consumer_destroy(callback_node)
        self._clear_node_cache(False)
        self.__purge_signal_members__()
        if recursive:
            for child in self._children:
                child._remove_element(True, remove_node)

    def _hydrate_node(self) -> None:
        self._hydrated = True
        if not self._is_remote_teleport_target:
            _normalize_hydration_text_runs(
                self._children, self._parent._get_node(), self._node_idx, _safe_component_id(self)
            )
        idx = self._node_idx
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
        for child in self._children:
            child._node_idx = idx
            child._hydrate_node()
            idx += child._node_count
            if _is_pure_adopted_static_element(child):
                continue
            if not child._mounted:
                task = scheduler.schedule(child._render(), render=True)
            else:
                task = scheduler.schedule(_hydration_render(child), render=True)
            self._pending_render_tasks.append((child, task))
            task.add_done_callback(self._on_hydrate_render_done)
        self._parent._re_index_children(False)

    def _on_hydrate_render_done(self, task: asyncio.Task) -> None:
        try:
            if task.cancelled():
                return
            exc = task.exception()
            if exc:
                logging.error(exc)
        finally:
            for entry in self._pending_render_tasks:
                if entry[1] is task:
                    self._pending_render_tasks.remove(entry)
                    break

    def _invalidate_belonging_component_cache(self) -> None:
        self._belonging_component_cache = None
        for child in self._children:
            child._invalidate_belonging_component_cache()
        pending = getattr(self, "_pending_children", None)
        if pending:
            for child in pending:
                child._invalidate_belonging_component_cache()

    @property
    def _parent(self) -> ElementWithChildren:
        return self.__parent

    @_parent.setter
    def _parent(self, parent: ElementWithChildren):
        if self._belonging_component_cache is not None or self._children:
            self._invalidate_belonging_component_cache()
        self.__parent = parent
        self._on_set_parent()

    @abstractmethod
    def _on_set_parent(self): ...


def _is_patchable(
    old: ElementAbstract,
    new: ElementAbstract,
    *,
    new_parent: ElementWithChildren | None = None,
) -> bool:
    if isinstance(old, TextElement) and isinstance(new, TextElement):
        return True
    if isinstance(old, DynamicElement) or isinstance(new, DynamicElement):
        return False
    if isinstance(old, ElementBase) and isinstance(new, ElementBase):
        old_ns, old_canonical = _resolve_namespace(old)
        if new_parent is not None:
            new_ns, new_canonical = _resolve_namespace(new, parent_override=new_parent)
        elif getattr(new, "_parent", None) is not None:
            new_ns, new_canonical = _resolve_namespace(new)
        else:
            old_parent = getattr(old, "_parent", None)
            if old_parent is not None:
                new_ns, new_canonical = _resolve_namespace(new, parent_override=old_parent)
            else:
                new_ns, new_canonical = _resolve_namespace(new)
        if old_ns != new_ns:
            return False
        if old_canonical != new_canonical:
            return False
        old_static = old._static_children
        new_static = new._static_children
        if old_static is not None or new_static is not None:
            return old_static is not None and new_static is not None and old_static.spec_id == new_static.spec_id
        return True
    return False


def _adopt_matched_child(old_child: ElementAbstract, new_child: ElementAbstract, old_node: DOMNode) -> None:
    if isinstance(new_child, TextElement) and isinstance(old_child, TextElement):
        new_child._adopt_node(old_node)
    elif isinstance(new_child, ElementBase) and isinstance(old_child, ElementBase):
        new_child._adopt_node(old_node)
        if new_child._static_children is not None and old_child._static_children is not None:
            new_child._static_dom_populated = True
        else:
            _patch_children(old_child._children, new_child._children)


def _reposition_node(element: ElementAbstract, new_index: int) -> None:
    node = element._node_cache
    if node is None:
        return
    parent = node.parentNode
    if _is_null_dom_node(parent) and not isinstance(element, DynamicElement):
        with suppress(AttributeError):
            parent = element._parent._get_node()
    if parent is None or _is_null_dom_node(parent):
        return
    if new_index < parent.childNodes.length:
        target = parent.childNodes[new_index]
        if node != target:
            parent.insertBefore(node, target)
    else:
        parent.appendChild(node)


def _patch_children(
    old_children: list[ElementAbstract],
    new_children: list[ElementAbstract],
    node_idx_offset: int = 0,
) -> list[ElementAbstract]:
    matched_old_indices: set[int] = set()

    for new_idx, new_child in enumerate(new_children):
        if (
            new_idx < len(old_children)
            and new_idx not in matched_old_indices
            and _is_patchable(old_children[new_idx], new_child)
            and old_children[new_idx]._node_cache is not None
        ):
            matched_old_indices.add(new_idx)
            old_child = old_children[new_idx]
            old_node = old_child._node_cache
            assert old_node is not None
            _adopt_matched_child(old_child, new_child, old_node)
            _reposition_node(new_child, node_idx_offset + new_idx)
        else:
            for old_idx, old_child in enumerate(old_children):
                if old_idx in matched_old_indices:
                    continue
                if _is_patchable(old_child, new_child) and old_child._node_cache is not None:
                    matched_old_indices.add(old_idx)
                    old_node = old_child._node_cache
                    assert old_node is not None
                    _adopt_matched_child(old_child, new_child, old_node)
                    _reposition_node(new_child, node_idx_offset + new_idx)
                    break

    for old_idx, old_child in enumerate(old_children):
        if old_idx in matched_old_indices:
            old_child._detach_from_node()
        else:
            old_child._remove_element(recursive=True, remove_node=True)

    return new_children


def _position_element_nodes(
    element: ElementAbstract,
    parent_node: DOMNode,
    start_idx: int,
) -> int:
    from webcompy.elements.types._teleport import TeleportElement

    if isinstance(element, TeleportElement):
        if element._inline:
            idx = start_idx
            for child in element._children:
                idx = _position_element_nodes(child, parent_node, idx)
            return idx
        node = element._get_anchor_node()
        if start_idx < parent_node.childNodes.length:
            ref_node = parent_node.childNodes[start_idx]
            if ref_node != node:
                parent_node.insertBefore(node, ref_node)
        else:
            parent_node.appendChild(node)
        if not element._mounted:
            element._mounted = True
        return start_idx + 1
    if isinstance(element, DynamicElement):
        idx = start_idx
        for child in element._children:
            idx = _position_element_nodes(child, parent_node, idx)
        return idx
    node = element._get_node()
    if not _is_null_dom_node(node):
        if start_idx < parent_node.childNodes.length:
            ref_node = parent_node.childNodes[start_idx]
            if ref_node != node:
                parent_node.insertBefore(node, ref_node)
        else:
            parent_node.appendChild(node)
        if not element._mounted:
            element._mounted = True
        return start_idx + element._node_count
    return start_idx + element._node_count


def _collect_owned_nodes(element: ElementAbstract, acc: list[DOMNode]) -> None:
    if isinstance(element, DynamicElement):
        for child in element._children:
            _collect_owned_nodes(child, acc)
    else:
        node = element._node_cache
        if node is not None:
            acc.append(node)
