"""Abstract base of the virtual DOM node hierarchy."""

from __future__ import annotations

from abc import abstractmethod
from typing import TYPE_CHECKING

from webcompy.di import inject
from webcompy.elements._dom_objs import DOMNode
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy.signal._base import CallbackConsumerNode
from webcompy.signal._container import SignalReceivable
from webcompy.signal._graph import consumer_destroy


def _is_null_dom_node(node: DOMNode | None) -> bool:
    return node is None or (not node and getattr(node, "nodeType", None) is None)


def _is_unclaimed_prerendered(node: DOMNode) -> bool:
    return bool(getattr(node, "__webcompy_prerendered_node__", False)) and not bool(
        getattr(node, "__webcompy_node__", False)
    )


class ElementAbstract(SignalReceivable):
    """Base class of all virtual DOM nodes.

    Manages the lifecycle shared by every element node: DOM node creation,
    mounting into the parent, hydration adoption of server-rendered nodes,
    callback cleanup, and explicit framework-owned signal disposal on
    removal without implicitly claiming borrowed attributes.

    """

    if not TYPE_CHECKING:
        __setattr__ = object.__setattr__

    _node_idx: int
    _node_cache: DOMNode | None = None
    _mounted: bool | None = None
    _remount_to: DOMNode | None = None
    _belonging_component_cache: str | None = None
    _callback_nodes: list[CallbackConsumerNode]
    _children: list[ElementAbstract] = []  # noqa: RUF012
    __parent: ElementAbstract

    def __init__(self) -> None:
        self._node_cache = None
        self._mounted = None
        self._remount_to = None
        self._belonging_component_cache = None
        self._callback_nodes: list[CallbackConsumerNode] = []

    @property
    def _parent(self) -> ElementAbstract:
        return self.__parent

    @_parent.setter
    def _parent(self, parent: ElementAbstract):
        if self._belonging_component_cache is not None:
            self._invalidate_belonging_component_cache()
        self.__parent = parent

    def _invalidate_belonging_component_cache(self) -> None:
        if self._belonging_component_cache is None:
            return
        self._belonging_component_cache = None
        from webcompy.elements.types._static import has_unmaterialized_static_children

        if has_unmaterialized_static_children(self):
            return
        for child in self._children:
            child._invalidate_belonging_component_cache()

    def _render_sync(self) -> bool:
        return False

    async def _render(self):
        self._mount_node()

    def _mount_node(self):
        if not self._mounted and not _is_null_dom_node(node := self._get_node()):
            parent = self._parent
            if getattr(parent, "_is_remote_teleport_target", False):
                parent._sync_remote_teleport_target()
            parent_node = parent._get_node()
            if self._mounted is None:
                if getattr(parent, "_fresh_append_active", False) or parent_node.childNodes.length <= self._node_idx:
                    parent_node.appendChild(node)
                else:
                    next_node = parent_node.childNodes[self._node_idx]
                    parent_node.insertBefore(node, next_node)
            elif not self._mounted and self._remount_to:
                parent_node.replaceChild(node, self._remount_to)
                self._remount_to = None
            self._mounted = True
        elif self._mounted and not _is_null_dom_node(node := self._get_node()) and _is_null_dom_node(node.parentNode):
            parent = self._parent
            if getattr(parent, "_is_remote_teleport_target", False):
                parent._sync_remote_teleport_target()
            parent_node = parent._get_node()
            if parent_node.childNodes.length <= self._node_idx:
                parent_node.appendChild(node)
            else:
                next_node = parent_node.childNodes[self._node_idx]
                parent_node.insertBefore(node, next_node)

    def _detach_node(self):
        if self._node_cache:
            parent_node = self._parent._get_node()
            remount = inject(DOM_PORT_KEY).create_text_node("")
            self._remount_to = remount
            parent_node.replaceChild(remount, self._node_cache)
            self._mounted = False

    @property
    def _is_remote_teleport_target(self) -> bool:
        return False

    def _sync_remote_teleport_target(self) -> None:
        return None

    @abstractmethod
    def _init_node(self) -> DOMNode: ...

    @abstractmethod
    def _create_node(self) -> DOMNode: ...

    def _get_belonging_component(self) -> str:
        cached = self._belonging_component_cache
        if cached is not None:
            return cached
        parent = getattr(self, "_parent", None)
        if parent is None:
            self._belonging_component_cache = ""
            return ""
        resolver = getattr(parent, "_get_belonging_component", None)
        if not callable(resolver):
            self._belonging_component_cache = ""
            return ""
        try:
            resolved = str(resolver() or "")
        except AttributeError:
            resolved = ""
        self._belonging_component_cache = resolved
        return resolved

    def _init_new_node(self, node: DOMNode) -> None:
        node.__webcompy_node__ = True

    def _hydrate_node(self) -> DOMNode | None:
        existing = self._get_existing_node()
        if existing and _is_unclaimed_prerendered(existing) and self._node_matches_existing(existing):
            self._adopt_node(existing)
            return existing
        else:
            if existing and not getattr(existing, "__webcompy_node__", False):
                from webcompy.hydration import record_mismatch

                record_mismatch(
                    "tag",
                    self._get_node_identity(),
                    getattr(existing, "nodeName", None),
                    self._get_belonging_component(),
                )
                existing.remove()
            node = self._build_hydrated_fallback_node()
            self._node_cache = node
            return node

    def _build_hydrated_fallback_node(self) -> DOMNode:
        node = self._create_node()
        self._init_new_node(node)
        return node

    def _get_node_identity(self) -> str:
        name = getattr(self, "_tag_name", None)
        if name:
            return str(name)
        return self.__class__.__name__

    def _node_matches_existing(self, existing: DOMNode) -> bool:
        return True

    def _adopt_node(self, node: DOMNode) -> None:
        self._node_cache = node
        self._mounted = True
        node.__webcompy_node__ = True

    def _add_callback_node(self, callback_node: CallbackConsumerNode):
        self._callback_nodes.append(callback_node)

    def _remove_element(self, recursive: bool = True, remove_node: bool = True):
        for callback_node in self._callback_nodes:
            consumer_destroy(callback_node)
        self._callback_nodes.clear()
        if remove_node and not _is_null_dom_node(self._node_cache):
            assert self._node_cache is not None
            self._node_cache.remove()
        self._clear_node_cache(False)
        self.__purge_signal_members__()
        del self

    def _detach_from_node(self) -> None:
        for cb in self._callback_nodes:
            consumer_destroy(cb)
        self._callback_nodes.clear()
        self._node_cache = None
        self._mounted = None
        self.__purge_signal_members__()

    @property
    def _node_count(self) -> int:
        return 1

    def _get_node(self) -> DOMNode:
        if self._node_cache is None:
            self._node_cache = self._init_node()
        return self._node_cache

    def _clear_node_cache(self, recursive: bool = True):
        self._node_cache = None
        self._mounted = None

    def _get_existing_node(self) -> DOMNode | None:
        if getattr(self._parent, "_fresh_append_active", False):
            return None
        if getattr(self._parent, "_is_remote_teleport_target", False):
            return None
        if not hasattr(self, "_node_idx"):
            return None
        parent_node = self._parent._get_node()
        if parent_node.childNodes.length > self._node_idx:
            return parent_node.childNodes[self._node_idx]
        return None
