"""Element base with children: rendering, hydration, and child bookkeeping."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from webcompy.di import inject
from webcompy.elements._dom_objs import DOMNode
from webcompy.elements.typealias._element_property import (
    AttrValue,
    ElementChildren,
    EventHandler,
)
from webcompy.elements.typealias._html_tag_names import HtmlTags
from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._text import TextElement
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy.signal import SignalBase

if TYPE_CHECKING:
    from webcompy.elements.types._static import _StaticChildrenSpec


def _utf16_length(value: str) -> int:
    return len(value.encode("utf-16-le", "surrogatepass")) // 2


def _text_run_matches_dom(parts: list[str], parent_node: DOMNode, dom_idx: int) -> bool:
    nodes = parent_node.childNodes
    if dom_idx + len(parts) > nodes.length:
        return False
    for k, part in enumerate(parts):
        node = nodes[dom_idx + k]
        if node.nodeName.lower() != "#text" or (node.textContent or "") != part:
            return False
    return True


def _materialize_empty_run(parts: list[str], parent_node: DOMNode, dom_idx: int) -> int:
    for _ in parts:
        node = inject(DOM_PORT_KEY).create_text_node("")
        node.__webcompy_prerendered_node__ = True
        if dom_idx < parent_node.childNodes.length:
            parent_node.insertBefore(node, parent_node.childNodes[dom_idx])
        else:
            parent_node.appendChild(node)
        dom_idx += 1
    return dom_idx


def _safe_component_id(element: ElementAbstract) -> str:
    resolver = getattr(element, "_get_belonging_component", None)
    if not callable(resolver):
        return ""
    try:
        return str(resolver() or "")
    except AttributeError:
        return ""


def _collect_consecutive_text_nodes(parent_node: DOMNode, dom_idx: int) -> list[DOMNode]:
    nodes = parent_node.childNodes
    text_nodes: list[DOMNode] = []
    k = dom_idx
    while k < nodes.length:
        candidate = nodes[k]
        if candidate.nodeName.lower() != "#text":
            break
        text_nodes.append(candidate)
        k += 1
    return text_nodes


def _coalesce_text_nodes(text_nodes: list[DOMNode], merged_text: str) -> DOMNode:
    primary = text_nodes[0]
    if len(text_nodes) > 1:
        was_prerendered = any(getattr(n, "__webcompy_prerendered_node__", False) for n in text_nodes)
        primary.textContent = merged_text
        if was_prerendered:
            primary.__webcompy_prerendered_node__ = True
        for extra in reversed(text_nodes[1:]):
            extra.remove()
    return primary


def _normalize_text_run(
    parts: list[str],
    parent_node: DOMNode,
    dom_idx: int,
    component_id: str,
) -> tuple[bool, int]:
    if _text_run_matches_dom(parts, parent_node, dom_idx):
        return True, dom_idx + len(parts)
    if all(part == "" for part in parts):
        return True, _materialize_empty_run(parts, parent_node, dom_idx)
    if dom_idx >= parent_node.childNodes.length:
        return True, dom_idx + len(parts)
    node = parent_node.childNodes[dom_idx]
    if node.nodeName.lower() != "#text":
        from webcompy.hydration import record_mismatch

        record_mismatch("tag", "#text", getattr(node, "nodeName", None), component_id)
        return False, dom_idx
    text_nodes = _collect_consecutive_text_nodes(parent_node, dom_idx)
    joined = "".join((n.textContent or "") for n in text_nodes)
    expected = "".join(parts)
    if joined != expected:
        from webcompy.hydration import record_mismatch

        record_mismatch("text", expected, joined, component_id)
        return False, dom_idx
    node = _coalesce_text_nodes(text_nodes, expected)
    remainder: DOMNode = node
    for part in parts[:-1]:
        remainder = remainder.splitText(_utf16_length(part))
        remainder.__webcompy_prerendered_node__ = True
    return True, dom_idx + len(parts)


def _normalize_hydration_text_runs(
    children: list[ElementAbstract],
    parent_node: DOMNode,
    start_idx: int,
    component_id: str,
) -> None:
    dom_idx = start_idx
    i = 0
    n = len(children)
    while i < n:
        child = children[i]
        if isinstance(child, TextElement):
            run: list[TextElement] = []
            j = i
            while j < n:
                next_child = children[j]
                if not isinstance(next_child, TextElement):
                    break
                run.append(next_child)
                j += 1
            parts = [c._get_text() for c in run]
            if len(run) == 1 and parts[0] != "":
                if dom_idx < parent_node.childNodes.length:
                    node = parent_node.childNodes[dom_idx]
                    if node.nodeName.lower() == "#text" and (node.textContent or "") != parts[0]:
                        text_nodes = _collect_consecutive_text_nodes(parent_node, dom_idx)
                        if (
                            len(text_nodes) > 1
                            and "".join((text_node.textContent or "") for text_node in text_nodes) == parts[0]
                        ):
                            _coalesce_text_nodes(text_nodes, parts[0])
                dom_idx += 1
            else:
                ok, dom_idx = _normalize_text_run(parts, parent_node, dom_idx, component_id)
                if not ok:
                    return
            i = j
        else:
            dom_idx += child._node_count
            i += 1


def _bind_adopted_dom_children(children: list[ElementAbstract], dom_parent: DOMNode) -> None:
    dom_nodes = dom_parent.childNodes
    if dom_nodes.length != len(children):
        return
    for idx, child in enumerate(children):
        dom_child = dom_nodes[idx]
        child._node_idx = idx
        child._node_cache = dom_child
        child._mounted = True
        dom_child.__webcompy_node__ = True
        if isinstance(child, ElementWithChildren):
            _bind_adopted_dom_children(child._children, dom_child)


class ElementWithChildren(ElementAbstract):
    _tag_name: HtmlTags
    _attrs: dict[str, AttrValue] = {}  # noqa: RUF012
    _event_handlers: dict[str, EventHandler] = {}  # noqa: RUF012
    _preserve_children: bool = False
    _static_children: _StaticChildrenSpec | None = None
    _static_dom_populated: bool = False
    _created_fresh_empty_node: bool = False
    _fresh_append_active: bool = False
    __parent: ElementWithChildren

    def __init__(self) -> None:
        self._node_cache = None
        self._belonging_component_cache = None
        self._callback_nodes: list[Any] = []
        self._event_handlers_added: dict[str, Any] = {}
        self._static_children = None
        self._static_dom_populated = False
        self._created_fresh_empty_node = False
        self._fresh_append_active = False
        if not hasattr(self, "_children_list"):
            self._children_list: list[ElementAbstract] = []

    @property  # type: ignore[override]
    def _children(self) -> list[ElementAbstract]:
        if self._static_children is not None:
            self._materialize_static_children()
        if not hasattr(self, "_children_list"):
            self._children_list = []
        return self._children_list

    @_children.setter
    def _children(self, value: list[ElementAbstract]) -> None:
        self._static_children = None
        self._static_dom_populated = False
        self._children_list = value

    def _materialize_static_children(self) -> None:
        spec = self._static_children
        if spec is None:
            return
        was_populated = self._static_dom_populated
        self._static_children = None
        self._static_dom_populated = False
        self._children_list = []
        idx = 0
        for raw_child in spec.materialize_children():
            child_ele = self._create_child_element(self, idx, raw_child)
            if child_ele is not None:
                self._children_list.append(child_ele)
                idx += child_ele._node_count
        if self._node_cache is not None and (was_populated or self._mounted):
            _bind_adopted_dom_children(self._children_list, self._node_cache)

    @property
    def _parent(self) -> ElementWithChildren:
        return self.__parent

    @_parent.setter
    def _parent(self, parent: ElementWithChildren):  # type: ignore
        if self._belonging_component_cache is not None:
            self._invalidate_belonging_component_cache()
        self.__parent = parent

    async def _render(self):
        await super()._render()
        if self._static_children is not None and self._static_dom_populated:
            self._created_fresh_empty_node = False
            return
        from webcompy.elements.types._dynamic import DynamicElement

        fresh_append = self._created_fresh_empty_node and not self._preserve_children
        self._created_fresh_empty_node = False
        self._fresh_append_active = fresh_append
        stayed_fresh = False
        try:
            idx = 0
            for child in self._children:
                if (isinstance(child, DynamicElement) and child.__class__.__name__ != "FragmentElement") or getattr(
                    child, "_pending_async_template", None
                ) is not None:
                    self._fresh_append_active = False
                child._node_idx = idx
                if not child._render_sync():
                    await child._render()
                idx += child._node_count
            stayed_fresh = self._fresh_append_active
        finally:
            self._fresh_append_active = False
        if not stayed_fresh and (node := self._get_node()) is not None and not self._preserve_children:
            extra = node.childNodes.length - self._children_length
            if extra > 0:
                from webcompy.hydration import record_mismatch

                record_mismatch(
                    "node-count", self._children_length, node.childNodes.length, self._get_belonging_component()
                )
                for _ in range(extra):
                    node.childNodes[-1].remove()

    def _hydrate_node(self):
        result = super()._hydrate_node()
        if self._static_children is not None:
            if self._mounted:
                self._static_dom_populated = True
            self._created_fresh_empty_node = False
            return result
        if (node := self._node_cache) is not None and not self._preserve_children:
            _normalize_hydration_text_runs(self._children, node, 0, _safe_component_id(self))
        idx = 0
        for child in self._children:
            child._node_idx = idx
            child._hydrate_node()
            idx += child._node_count
        if (node := self._get_node()) is not None and not self._preserve_children:
            extra = node.childNodes.length - self._children_length
            if extra > 0:
                from webcompy.hydration import record_mismatch

                record_mismatch(
                    "node-count", self._children_length, node.childNodes.length, self._get_belonging_component()
                )
                for _ in range(extra):
                    node.childNodes[-1].remove()
        self._created_fresh_empty_node = False
        return result

    def _get_processed_attrs(self):
        pending_css_refs = getattr(self, "_pending_css_refs", ())
        if pending_css_refs:
            from webcompy.css._collector import _record_css_refs

            _record_css_refs(pending_css_refs)
        attrs = {name: self._proc_attr(value) for name, value in self._attrs.items()}
        if "webcompy-component" not in self._attrs:
            belonging = self._get_belonging_component()
            if belonging:
                attrs["webcompy-cid-" + belonging] = ""
        return attrs

    def _proc_attr(self, value: AttrValue):
        obj = value.value if isinstance(value, SignalBase) else value
        if isinstance(obj, bool):
            return "" if obj else None
        elif isinstance(obj, int):
            return str(obj)
        else:
            return str(obj)

    def _remove_element(self, recursive: bool = True, remove_node: bool = True):
        super()._remove_element(recursive, remove_node)
        if recursive and self._static_children is None:
            for child in self._children:
                child._remove_element(True, False)

    def _create_child_element(
        self,
        parent: ElementWithChildren,
        node_idx: int | None,
        child: ElementChildren,
    ):
        if child is None:
            return None
        from webcompy.elements._dsl import SlotEntry

        if isinstance(child, SlotEntry):
            from webcompy.components._libs import WebComPyComponentException

            raise WebComPyComponentException(
                f"slot({child.name!r}) can only be used directly inside a component subscript '[...]'"
            )
        elif isinstance(child, (str, SignalBase)):
            element = TextElement(child)
        else:
            element = child
        if node_idx is not None:
            element._node_idx = node_idx
        element._parent = parent
        return element

    @property
    def _children_length(self) -> int:
        return sum(child._node_count for child in self._children)

    def _re_index_children(self, recursive: bool = False):
        if self._static_children is not None:
            return
        from webcompy.elements.types._dynamic import DynamicElement

        idx = getattr(self, "_node_idx", 0) if isinstance(self, DynamicElement) else 0
        for c_idx in range(len(self._children)):
            child = self._children[c_idx]
            old_idx = getattr(child, "_node_idx", 0)
            child._node_idx = idx
            if not recursive and isinstance(child, DynamicElement) and child._node_idx != old_idx:
                child._re_index_children(False)
            idx += child._node_count
        if recursive:
            for child in self._children:
                if isinstance(child, ElementWithChildren):
                    child._re_index_children(True)

    def _append_child(self, child: ElementChildren):
        node_idx = 0 if not self._children else self._children[-1]._node_idx + self._children[-1]._node_count
        child_ele = self._create_child_element(self, node_idx, child)
        if child_ele is not None:
            self._children.append(child_ele)

    def _insert_child(self, index: int, child: ElementChildren):
        child_ele = self._create_child_element(self, None, child)
        if child_ele is not None:
            self._children.insert(index, child_ele)
            self._re_index_children(False)

    def _pop_child(self, index: int, re_index: bool = False):
        self._children[index]._remove_element()
        del self._children[index]
        if re_index:
            self._re_index_children(False)

    def _clear_node_cache(self, recursive: bool = True):
        super()._clear_node_cache()
        self._static_dom_populated = False
        if recursive and self._static_children is None:
            for child in self._children:
                child._clear_node_cache(True)

    def _get_belonging_components(self) -> tuple[Any, ...]:
        return self._parent._get_belonging_components()
