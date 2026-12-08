"""Sequence-to-children repetition elements with keyed reconciliation."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from itertools import chain
from typing import Any, TypeVar, overload

from webcompy.elements._dom_objs import DOMNode
from webcompy.elements.typealias._element_property import ElementChildren
from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._dynamic import (
    DynamicElement,
    _collect_owned_nodes,
    _position_element_nodes,
    _run_refresh_sync,
    _subtree_has_async_setup,
    _subtree_needs_render,
)
from webcompy.elements.types._text import NewLine
from webcompy.exception import WebComPyException
from webcompy.signal import SignalBase
from webcompy.signal._computed import _claim_owned_computed, _OwnedComputed

K = TypeVar("K", str, int)
V = TypeVar("V")


class RepeatElement(DynamicElement):
    """Element rendering one child per item of a reactive sequence.

    A ``ReactiveList`` or ``ReactiveDict`` signal drives the children. When
    keys are available (dict items, or list items through ``key``), updates
    reconcile by key and reuse DOM nodes instead of rebuilding them.

    Args:
        sequence: Reactive list or dict signal providing the items.
        template: Callable building children for one item, optionally
            receiving the key as a second argument.
        key: Callable deriving a stable key from a list item; disallowed
            for dict sequences.

    Raises:
        ValueError: When ``sequence`` is not a signal, or ``key`` is given
            for a dict sequence.

    """

    _key_to_child: dict[str | int, ElementAbstract]
    _children_keys: list[str | int]

    @overload
    def __init__(
        self,
        sequence: SignalBase[dict[K, V]],
        template: Callable[[V], ElementChildren],
    ) -> None: ...

    @overload
    def __init__(
        self,
        sequence: SignalBase[dict[K, V]],
        template: Callable[[V, K], ElementChildren],
    ) -> None: ...

    @overload
    def __init__(
        self,
        sequence: SignalBase[list[V]],
        template: Callable[[V], ElementChildren],
    ) -> None: ...

    @overload
    def __init__(
        self,
        sequence: SignalBase[list[V]],
        template: Callable[[V, int], ElementChildren],
    ) -> None: ...

    @overload
    def __init__(
        self,
        sequence: SignalBase[list[V]],
        template: Callable[[V, K], ElementChildren],
        key: Callable[[V], K],
    ) -> None: ...

    def __init__(
        self,
        sequence: SignalBase[dict[K, V]] | SignalBase[list[V]],
        template: Callable[[V], ElementChildren] | Callable[[V, K], ElementChildren],
        key: Callable[[V], K] | None = None,
    ) -> None:
        if not isinstance(sequence, SignalBase):
            raise ValueError("Argument 'sequence' must be Signal Object.")
        is_dict = isinstance(sequence.value, dict)
        if is_dict and key is not None:
            raise ValueError("Argument 'key' is not allowed when sequence is a ReactiveDict.")

        self._is_dict = is_dict
        self._sequence: SignalBase[Any] = sequence
        self._has_key = is_dict or key is not None
        self._key_fn: Callable[[Any], str | int] | None = key if not is_dict else None

        if is_dict or key is not None:
            self._two_arg_template: Callable[[Any, str | int], ElementChildren] | None = template  # type: ignore[assignment]
            self._single_arg_template: Callable[[Any], ElementChildren] | None = None
        else:
            self._two_arg_template = None
            self._single_arg_template = template  # type: ignore[assignment]

        self._key_to_child = {}
        self._children_keys = []
        self._signal_activated = False
        self._adoption_preserved = False
        super().__init__()
        _claim_owned_computed(self, "_sequence", sequence)

    def _call_template(self, v: Any, k: str | int) -> ElementChildren:
        if self._two_arg_template is not None:
            return self._two_arg_template(v, k)
        return self._single_arg_template(v)  # type: ignore[misc]

    def _on_set_parent(self):
        if self._children:
            for child in self._children:
                child._parent = self._parent
            return
        self._children = self._generate_children()
        if self._has_key:
            self._populate_key_map()

    def _hydrate_node(self):
        super()._hydrate_node()
        if self._has_key:
            self._populate_key_map()
        self._adoption_preserved = bool(self._children) and any(child._mounted for child in self._children)

    def _populate_key_map(self):
        self._key_to_child = {}
        self._children_keys = []
        if self._is_dict:
            dict_value = self._sequence.value
            for child, k in zip(self._children, dict_value, strict=True):
                self._key_to_child[k] = child
                self._children_keys.append(k)
        elif self._key_fn is not None:
            for child, item in zip(self._children, self._sequence.value, strict=True):
                k = self._key_fn(item)
                self._key_to_child[k] = child
                self._children_keys.append(k)
        else:
            for child, item in zip(self._children, self._sequence.value, strict=True):
                self._key_to_child[id(item)] = child
                self._children_keys.append(id(item))

    def _iter_items(self) -> list[tuple[Any, str | int]]:
        if self._is_dict:
            return [(v, k) for k, v in self._sequence.value.items()]
        elif self._key_fn is not None:
            return [(item, self._key_fn(item)) for item in self._sequence.value]
        else:
            return [(item, idx) for idx, item in enumerate(self._sequence.value)]

    def _generate_children(self):
        items = self._iter_items()
        return list(
            filter(
                None,
                map(
                    partial(self._create_child_element, self._parent, None),
                    [self._call_template(v, k) for v, k in items],
                ),
            )
        )

    async def _render(self):
        has_async = bool(self._children) and _subtree_has_async_setup(self)
        await self._refresh()
        if not self._signal_activated:
            self._signal_activated = True
            callback = self._refresh if has_async else self._refresh_sync
            self._add_callback_node(self._sequence.on_after_updating(callback))

    def _refresh_sync(self, *args: Any):
        _run_refresh_sync(self._refresh, *args)

    async def _refresh(self, *args: Any):
        try:
            parent_node = self._parent._get_node()
            if not parent_node:
                raise WebComPyException(f"'{self.__class__.__name__}' does not have its parent.")
            self._sync_remote_teleport_target()
            if self._has_key and self._signal_activated and self._children_keys:
                await self._reconcile_children()
            elif self._adoption_preserved and self._children and any(c._mounted for c in self._children):
                self._adoption_preserved = False
                if self._has_key:
                    self._populate_key_map()
                _position_element_nodes(self, parent_node, self._node_idx)
            else:
                self._cancel_pending_render_tasks()
                for _ in range(len(self._children)):
                    self._children.pop(-1)._remove_element()
                self._children = self._generate_children()
                idx = self._node_idx
                for child in self._children:
                    child._node_idx = idx
                    await child._render()
                    idx += child._node_count
                if self._has_key:
                    self._populate_key_map()
            self._parent._re_index_children(False)
        except WebComPyException:
            raise
        except Exception as err:
            from webcompy.elements.types._error_boundary import route_error_deferred

            route_error_deferred(self, err)

    async def _reconcile_children(self):
        items = self._iter_items()
        new_keys: list[str | int] = [k for _, k in items]

        seen_keys: set[str | int] = set()
        for k in new_keys:
            if k in seen_keys:
                raise WebComPyException(f"Duplicate key: {k!r}")
            seen_keys.add(k)

        new_key_set = set(new_keys)
        old_key_set = set(self._children_keys)

        removed_keys = old_key_set - new_key_set
        for k in removed_keys:
            child = self._key_to_child.pop(k)
            stale_nodes: list[DOMNode] = []
            _collect_owned_nodes(child, stale_nodes)
            self._cancel_pending_render_tasks_for(child)
            child._remove_element()
            for node in stale_nodes:
                if node.parentNode is not None:
                    node.remove()

        parent_node = self._parent._get_node()
        new_children: list[ElementAbstract] = []
        new_key_to_child: dict[str | int, ElementAbstract] = {}
        newly_created: set[int] = set()

        node_offset = self._node_idx
        for v, k in items:
            if k in self._key_to_child:
                child = self._key_to_child[k]
                new_key_to_child[k] = child
                new_children.append(child)
            else:
                child_element = self._create_child_element(self._parent, None, self._call_template(v, k))
                if child_element is not None:
                    new_key_to_child[k] = child_element
                    new_children.append(child_element)
                    newly_created.add(len(new_children) - 1)

        for c_idx, child in enumerate(new_children):
            child._node_idx = node_offset
            if c_idx in newly_created:
                await child._render()
            elif isinstance(child, DynamicElement):
                if not child._hydrated and _subtree_needs_render(child):
                    await child._render()
                else:
                    _position_element_nodes(child, parent_node, child._node_idx)
            else:
                if child._node_cache is None:
                    await child._render()
                node = child._get_node()
                if node:
                    expected_idx = child._node_idx
                    if expected_idx < parent_node.childNodes.length:
                        ref_node = parent_node.childNodes[expected_idx]
                        if ref_node != node:
                            parent_node.insertBefore(node, ref_node)
                    elif expected_idx >= parent_node.childNodes.length:
                        parent_node.appendChild(node)
                    if not child._mounted:
                        child._mounted = True
            node_offset += child._node_count

        self._children = new_children
        self._children_keys = new_keys
        self._key_to_child = new_key_to_child


class MultiLineTextElement(RepeatElement):
    """Text element rendering each line of a multi-line value as a separate node.

    The string (or reactive value) is split on ``\\n`` and each line becomes
    a text node followed by a ``NewLine`` element, so the line breaks react
    to value changes through the underline repeat machinery.

    Args:
        text: Static string or reactive value whose multi-line text is rendered.

    """

    def __init__(self, text: str | SignalBase[Any]) -> None:
        super().__init__(
            _OwnedComputed(
                lambda: list(
                    chain.from_iterable(
                        map(
                            lambda line: (line, NewLine()),
                            str(text.value if isinstance(text, SignalBase) else text).split("\n"),
                        )
                    )
                )[:-1]
            ),
            lambda s: s,
        )
