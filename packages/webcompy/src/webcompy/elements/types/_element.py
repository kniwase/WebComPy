"""Concrete DOM element nodes with attributes, event handlers, and two-way binding."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from inspect import iscoroutinefunction
from typing import TYPE_CHECKING, Any, cast

from webcompy.aio import resolve_async
from webcompy.di import inject
from webcompy.elements._bind import expand_bind_attr
from webcompy.elements._dom_objs import DOMEvent, DOMNode
from webcompy.elements.typealias._element_property import (
    AttrValue,
    ElementChildren,
    EventHandler,
)
from webcompy.elements.typealias._html_tag_names import HtmlTags
from webcompy.elements.types._abstract import ElementAbstract, _is_unclaimed_prerendered
from webcompy.elements.types._base import ElementWithChildren
from webcompy.elements.types._refference import DomNodeRef
from webcompy.ports._keys import DOM_PORT_KEY, FFI_PORT_KEY
from webcompy.signal import SignalBase
from webcompy.signal._computed import _claim_owned_computed, _OwnedComputed
from webcompy.signal._graph import consumer_destroy

if TYPE_CHECKING:
    from webcompy.elements._dsl import _DslElementConfig
    from webcompy.elements.types._static import _StaticChildrenSpec


def _generate_event_handler(_event_handler: EventHandler, element: ElementBase) -> Callable[[DOMEvent], Any]:
    def _route_error(err: Exception) -> None:
        from webcompy.elements.types._error_boundary import route_error_sync

        route_error_sync(element, err, is_event_error=True)

    def event_handler(ev: Any):
        if iscoroutinefunction(_event_handler):
            resolve_async(_event_handler(ev), on_error=_route_error)
        else:
            try:
                _event_handler(ev)
            except Exception as err:
                _route_error(err)

    return inject(FFI_PORT_KEY).create_proxy(event_handler)


_HTML_NAMESPACE = "http://www.w3.org/1999/xhtml"
_SVG_NAMESPACE = "http://www.w3.org/2000/svg"
_MATHML_NAMESPACE = "http://www.w3.org/1998/Math/MathML"


def _is_component_node(node: Any) -> bool:
    return any(
        cls.__name__ == "Component" and cls.__module__ == "webcompy.components._component" for cls in type(node).__mro__
    )


def _is_teleport_node(node: Any) -> bool:
    return any(
        cls.__name__ == "TeleportElement" and cls.__module__ == "webcompy.elements.types._teleport"
        for cls in type(node).__mro__
    )


def _resolve_namespace(element: Any, *, parent_override: Any = None) -> tuple[str, str]:
    element_tag = getattr(element, "_tag_name", None)
    if _is_component_node(element):
        return (_HTML_NAMESPACE, element_tag.lower() if isinstance(element_tag, str) else "")
    if not isinstance(element_tag, str):
        return (_HTML_NAMESPACE, str(element_tag or ""))
    chain: list[Any] = [element]
    visited: set[int] = {id(element)}
    current: Any = element
    while True:
        if current is element and parent_override is not None:
            parent = parent_override
        else:
            parent = getattr(current, "_parent", None)
        if parent is None or not isinstance(parent, ElementAbstract):
            break
        parent_id = id(parent)
        if parent_id in visited:
            break
        visited.add(parent_id)
        if _is_component_node(parent):
            break
        if _is_teleport_node(parent) and not getattr(parent, "_inline", False):
            break
        chain.append(parent)
        current = parent
    active_ns = _HTML_NAMESPACE
    node_ns = _HTML_NAMESPACE
    canonical = element_tag.lower()
    for node in reversed(chain):
        tag = getattr(node, "_tag_name", None)
        if not isinstance(tag, str):
            continue
        tag_lower = tag.lower()
        if active_ns == _HTML_NAMESPACE:
            if tag_lower == "svg":
                node_ns = _SVG_NAMESPACE
                canonical = "svg"
                active_ns = _SVG_NAMESPACE
            elif tag_lower == "math":
                node_ns = _MATHML_NAMESPACE
                canonical = "math"
                active_ns = _MATHML_NAMESPACE
            else:
                node_ns = _HTML_NAMESPACE
                canonical = tag_lower
        elif active_ns == _SVG_NAMESPACE:
            if tag_lower == "foreignobject":
                node_ns = _SVG_NAMESPACE
                canonical = "foreignObject"
                active_ns = _HTML_NAMESPACE
            else:
                node_ns = _SVG_NAMESPACE
                canonical = tag
        else:
            node_ns = _MATHML_NAMESPACE
            canonical = tag
    return (node_ns, canonical)


_WEBCOMPY_INTERNAL_ATTRS = frozenset({"id", "webcompy-component", "data-wc-id"})

_TELEPORT_MARKER_PREFIXES = ("wc-teleport-block:", "wc-teleport-block-end:")


def _is_teleport_block_marker(node: DOMNode) -> bool:
    """Return whether ``node`` is an unclaimed Teleport SSR block marker.

    Args:
        node: Candidate sibling node.

    Returns:
        ``True`` for comment nodes carrying Teleport block marker data.

    """
    if node.nodeName.lower() != "#comment":
        return False
    data = str(node.textContent or "")
    return data.startswith(_TELEPORT_MARKER_PREFIXES)


class ElementBase(ElementWithChildren):
    """Base of concrete DOM element nodes.

    Handles DOM node creation and hydration adoption, applying the
    processed attributes, reactive attribute updates, event listeners, and
    two-way bind property callbacks to the underlying node.

    """

    _ref: DomNodeRef | None
    _event_handlers_added: dict[str, Any]
    _bind_property_attrs: set[str]
    _bind_property_callbacks: list[tuple[SignalBase, str]]
    _deferred_computed_attrs: dict[str, Callable[[], Any]]

    def _ensure_reactive_attrs(self) -> None:
        if not getattr(self, "_attrs_claimed", True):
            self._attrs_claimed = True
            for name, value in list(self._attrs.items()):
                if isinstance(value, _OwnedComputed):
                    clone_fn = getattr(value, "_clone", None)
                    if value._claimed and callable(clone_fn):
                        value = clone_fn()
                        self._attrs[name] = value
                    _claim_owned_computed(self, f"__attr_{name}", value)
        deferred = getattr(self, "_deferred_computed_attrs", None)
        if not deferred:
            return
        pending = list(deferred.items())
        deferred.clear()
        for name, factory in pending:
            computed = factory()
            self._attrs[name] = computed
            _claim_owned_computed(self, f"__attr_{name}", computed)
            for dep_idx, dep in enumerate(getattr(computed, "_inner_owned", ())):
                _claim_owned_computed(self, f"__attr_{name}_dep_{dep_idx}", dep)

    def _get_processed_attrs(self):
        self._ensure_reactive_attrs()
        return super()._get_processed_attrs()

    def _adopt_node(self, node: DOMNode) -> None:
        self._node_cache = node
        self._mounted = True
        if self._static_children is not None:
            self._static_dom_populated = True
        node.__webcompy_node__ = True
        current_attrs = self._get_processed_attrs()
        existing_attr_names = set(node.getAttributeNames())
        preserve_all = self._preserves_all_node_attributes()
        for name in existing_attr_names - set(current_attrs.keys()) - _WEBCOMPY_INTERNAL_ATTRS:
            if preserve_all and not name.startswith("webcompy-"):
                continue
            from webcompy.hydration import record_mismatch

            record_mismatch("attribute", None, node.getAttribute(name), self._get_belonging_component())
            node.removeAttribute(name)
        for name, value in current_attrs.items():
            if value is not None:
                existing = node.getAttribute(name)
                if existing != value:
                    from webcompy.hydration import record_mismatch

                    record_mismatch("attribute", value, existing, self._get_belonging_component())
                    node.setAttribute(name, value)
            elif node.hasAttribute(name):
                from webcompy.hydration import record_mismatch

                record_mismatch("attribute", None, node.getAttribute(name), self._get_belonging_component())
                node.removeAttribute(name)
        self._bind_node_interactions(node)

    def _get_node_identity(self) -> str:
        return _resolve_namespace(self)[1]

    def _node_matches_existing(self, existing: DOMNode) -> bool:
        ns, canonical = _resolve_namespace(self)
        existing_ns = getattr(existing, "namespaceURI", _HTML_NAMESPACE)
        if existing_ns != ns:
            return False
        if ns == _HTML_NAMESPACE:
            return existing.nodeName.lower() == canonical
        return existing.nodeName == canonical

    def _preserves_all_node_attributes(self) -> bool:
        return False

    def _init_node(self) -> DOMNode:
        existing_node = self._get_existing_node()
        if existing_node:
            if _is_unclaimed_prerendered(existing_node) and self._node_matches_existing(existing_node):
                self._adopt_node(existing_node)
                return existing_node
            # preserve framework-managed sibling nodes at this index
            elif not getattr(existing_node, "__webcompy_node__", False):
                # An unclaimed Teleport block marker is a boundary sibling,
                # not a hydration mismatch: leave it attached (its owner
                # removes it later by marker-value scan) and let the fresh
                # node insert before it, so a block's start/end markers are
                # never separated from the content they delimit.
                if _is_teleport_block_marker(existing_node):
                    pass
                else:
                    from webcompy.hydration import record_mismatch

                    record_mismatch(
                        "tag",
                        self._get_node_identity(),
                        getattr(existing_node, "nodeName", None),
                        self._get_belonging_component(),
                    )
                    existing_node.remove()
        return self._build_new_or_static_node()

    def _build_hydrated_fallback_node(self) -> DOMNode:
        return self._build_new_or_static_node()

    def _build_new_or_static_node(self) -> DOMNode:
        if self._static_children is not None:
            ns, canonical = _resolve_namespace(self)
            if ns == _HTML_NAMESPACE:
                processed_attrs = self._get_processed_attrs()
                belonging = "" if "webcompy-component" in self._attrs else (self._get_belonging_component() or "")
                static_node = inject(DOM_PORT_KEY)._create_static_element(
                    canonical,
                    processed_attrs,
                    static_spec=self._static_children,
                    belonging_component=belonging,
                )
                if static_node is not None:
                    self._static_dom_populated = True
                    self._init_static_new_node(static_node)
                    return static_node
            self._materialize_static_children()
        node = self._create_node()
        self._created_fresh_empty_node = True
        self._init_new_node(node)
        return node

    def _create_node(self) -> DOMNode:
        ns, canonical = _resolve_namespace(self)
        if ns == _HTML_NAMESPACE:
            return inject(DOM_PORT_KEY).create_element(canonical)
        return inject(DOM_PORT_KEY).create_element_ns(ns, canonical)

    def _bind_node_interactions(self, node: DOMNode) -> None:
        self._ensure_reactive_attrs()
        for name, value in self._attrs.items():
            if isinstance(value, SignalBase):
                self._add_callback_node(value.on_after_updating(self._generate_attr_updater(name)))
        self._register_bind_property_callbacks()
        self._event_handlers_added = {}
        for name, func in self._event_handlers.items():
            event_handler = _generate_event_handler(func, self)
            node.addEventListener(name, event_handler, False)
            self._event_handlers_added[name] = event_handler
        if self._ref:
            self._ref.__init_node__(node)

    def _init_static_new_node(self, node: DOMNode) -> None:
        node.__webcompy_node__ = True
        self._bind_node_interactions(node)

    def _init_new_node(self, node: DOMNode) -> None:
        node.__webcompy_node__ = True
        for name, value in self._get_processed_attrs().items():
            if value is not None:
                node.setAttribute(name, value)
        self._bind_node_interactions(node)

    def _generate_attr_updater(self, name: str):
        bind_property_attrs = getattr(self, "_bind_property_attrs", set())

        def update_attr(new_value: Any, name: str = name):
            node = self._get_node()
            if node is not None:
                value = self._proc_attr(new_value)
                if value is None:
                    node.removeAttribute(name)
                else:
                    node.setAttribute(name, value)
                if name in bind_property_attrs:
                    if name == "checked":
                        node.checked = bool(new_value)
                    else:
                        node.value = value or ""

        return update_attr

    def _register_bind_property_callbacks(self) -> None:
        for signal, prop_name in getattr(self, "_bind_property_callbacks", ()):
            self._add_callback_node(signal.on_after_updating(self._generate_property_updater(prop_name)))

    def _generate_property_updater(self, name: str):
        def update_property(new_value: Any, name: str = name):
            node = self._get_node()
            if node is not None:
                if name == "checked":
                    node.checked = bool(new_value)
                else:
                    node.value = self._proc_attr(new_value) or ""

        return update_property

    def _init_children(self, children: Iterable[ElementChildren]):
        for idx in range(len(self._children) - 1, -1, -1):
            self._pop_child(idx)
        for child in children:
            if child is not None:
                self._append_child(child)

    def _detach_from_node(self) -> None:
        node = self._node_cache
        if node:
            for name, handler in self._event_handlers_added.items():
                node.removeEventListener(name, handler)
                if hasattr(handler, "destroy"):
                    handler.destroy()
            self._event_handlers_added.clear()
        for cb in self._callback_nodes:
            consumer_destroy(cb)
        self._callback_nodes.clear()
        if self._ref:
            self._ref.__reset_node__()
        self._node_cache = None
        self._mounted = None
        self._static_dom_populated = False
        self.__purge_signal_members__()

    def _remove_element(self, recursive: bool = True, remove_node: bool = True):
        node = self._node_cache
        for name, event_handler in self._event_handlers_added.items():
            if node is not None:
                node.removeEventListener(name, event_handler)
            if hasattr(event_handler, "destroy"):
                event_handler.destroy()
        self._event_handlers_added.clear()
        if self._ref is not None:
            self._ref.__reset_node__()
        super()._remove_element(recursive, remove_node)


class Element(ElementBase):
    """A DOM element node with attributes, events, children, and a ``:bind`` option.

    Attribute values may be reactive signals, events bind via ``event()``
    keys, ``:ref`` captures the node in a ``DomNodeRef``, and ``:bind`` sets
    up two-way form control binding.

    Args:
        tag_name: HTML, SVG, or MathML tag name rendered by this element.
        attrs: Attribute name-to-value mapping; values may be reactive.
        events: Event name-to-handler mapping.
        ref: Reference receiving the created DOM node.
        children: Child elements, strings, or reactive values.
        preserve_children: When ``True`` the element's DOM children are
            managed externally and never reconciled by the framework.
        _dsl_config: Retained pre-expansion configuration used for immutable
            subscript derivation.
        _deferred_computed_attrs: Factories creating element-owned reactive
            attribute computeds on render or mount.
        _defer_bind_computed: When ``True``, defer radio ``:bind`` computed
            creation until render or mount.
        _key: Optional reconciliation key metadata never emitted to the DOM.

    """

    def __init__(
        self,
        tag_name: HtmlTags | str,
        attrs: dict[str, AttrValue] | None = None,
        events: dict[str, EventHandler] | None = None,
        ref: DomNodeRef | None = None,
        children: Iterable[ElementChildren] | None = None,
        *,
        preserve_children: bool = False,
        _dsl_config: _DslElementConfig | None = None,
        _deferred_computed_attrs: dict[str, Callable[[], Any]] | None = None,
        _defer_bind_computed: bool = False,
        _key: str | int | None = None,
    ) -> None:
        self._tag_name = cast("HtmlTags", tag_name)
        attrs = attrs if attrs else dict()
        events = events if events else dict()
        children = list(children) if children else list()
        self._bind_property_attrs: set[str] = set()
        self._bind_property_callbacks: list[tuple[SignalBase, str]] = []
        self._deferred_computed_attrs: dict[str, Callable[[], Any]] = (
            dict(_deferred_computed_attrs) if _deferred_computed_attrs else {}
        )
        self._dsl_config: _DslElementConfig | None = _dsl_config
        self._reconciliation_key: str | int | None = _key
        self._pending_css_refs: tuple[Any, ...] = ()
        if ":bind" in attrs:
            self._bind_property_attrs, self._bind_property_callbacks = expand_bind_attr(
                self._tag_name.lower(),
                attrs,
                events,
                children,
                deferred_computed_attrs=self._deferred_computed_attrs if _defer_bind_computed else None,
            )
        self._attrs = attrs
        self._event_handlers = events
        self._ref = ref
        self._preserve_children = preserve_children
        self._children = []
        super().__init__()
        self._attrs_claimed = _dsl_config is None
        if self._attrs_claimed:
            for name, value in self._attrs.items():
                _claim_owned_computed(self, f"__attr_{name}", value)
        self._init_children(children)

    def __getitem__(self, children: Any) -> Element:
        """Return a new element with the supplied children attached.

        Args:
            children: Single child or tuple of children passed in ``[...]``.

        Returns:
            A new ``Element`` derived from this element's retained
            configuration.

        Raises:
            WebComPyException: If this element was not created by an
                ``ElementFactory``, is a void element, or already has children.

        """
        from webcompy.elements._dsl import _build_element_from_config, _flatten_children
        from webcompy.exception import WebComPyException

        config = getattr(self, "_dsl_config", None)
        if config is None:
            raise WebComPyException("Subscript children '[...]' are only supported on lowercase DSL elements")
        if config.is_void:
            raise WebComPyException(f"Void element '<{self._tag_name}>' cannot have children")
        if config.has_children or self._children:
            raise WebComPyException(f"Element '<{self._tag_name}>' already has children")
        if config.ref is not None:
            if config.ref_consumed:
                raise WebComPyException(f"Element '<{self._tag_name}>' with ref= cannot be subscripted more than once")
            config.ref_consumed = True
        flat = _flatten_children(children)
        return _build_element_from_config(config, flat, has_children=True)

    def _render_sync(self) -> bool:
        if type(self) is Element and self._static_children is not None:
            self._mount_node()
            return self._static_children is not None and self._static_dom_populated
        return False

    @classmethod
    def _with_static_children(
        cls,
        tag_name: HtmlTags | str,
        attrs: dict[str, AttrValue] | None,
        events: dict[str, EventHandler] | None,
        ref: DomNodeRef | None,
        static_children: _StaticChildrenSpec,
        *,
        preserve_children: bool = False,
    ) -> Element:
        inst = cls.__new__(cls)
        inst._tag_name = cast("HtmlTags", tag_name)
        inst._bind_property_attrs = set()
        inst._bind_property_callbacks = []
        inst._attrs = attrs if attrs else {}
        inst._event_handlers = events if events else {}
        inst._ref = ref
        inst._preserve_children = preserve_children
        inst._children_list = []
        super(Element, inst).__init__()
        inst._static_children = static_children
        inst._static_dom_populated = False
        inst._pending_css_refs = ()
        inst._attrs_claimed = True
        for name, value in inst._attrs.items():
            _claim_owned_computed(inst, f"__attr_{name}", value)
        return inst
