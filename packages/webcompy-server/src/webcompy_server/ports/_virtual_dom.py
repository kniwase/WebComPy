"""In-memory virtual DOM for server-side rendering."""

from __future__ import annotations

import time
from collections.abc import Callable
from html.parser import HTMLParser
from typing import Any

from webcompy.ports._dom import DOMEvent, DOMNode, DOMNodeList

_HTML_NAMESPACE = "http://www.w3.org/1999/xhtml"

_LAZY_VOID_ELEMENTS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)


class _LazyHTMLParser(HTMLParser):
    def __init__(self, root: VirtualDOMNode) -> None:
        super().__init__(convert_charrefs=True)
        self._node_cls = type(root)
        self._stack: list[VirtualDOMNode] = [root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        el = self._create_element_node(tag_lower, attrs)
        if tag_lower not in _LAZY_VOID_ELEMENTS:
            self._stack.append(el)
            if tag_lower in ("title", "textarea"):
                self.set_cdata_mode(tag_lower)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._create_element_node(tag.lower(), attrs)

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        for idx in range(len(self._stack) - 1, 0, -1):
            if self._stack[idx]._tag_name == tag_lower:
                del self._stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        if not data:
            return
        parent = self._stack[-1]
        if parent._children:
            last = parent._children[-1]
            if last.nodeType == 3 and isinstance(last, VirtualDOMNode):
                last._text_content = (last._text_content or "") + data
                return
        text_node = self._node_cls("#text", node_type=3, text_content=data)
        text_node._parent = parent
        parent._children.append(text_node)

    def handle_comment(self, data: str) -> None:
        parent = self._stack[-1]
        comment_node = self._node_cls("#comment", node_type=8, text_content=data)
        comment_node._parent = parent
        parent._children.append(comment_node)

    def _create_element_node(
        self,
        tag_lower: str,
        attrs: list[tuple[str, str | None]],
    ) -> VirtualDOMNode:
        parent = self._stack[-1]
        el = self._node_cls(tag_lower)
        for name, value in attrs:
            el._attributes[name] = "" if value is None else value
        el._parent = parent
        parent._children.append(el)
        return el


class VirtualDOMEvent:
    """Virtual DOM event for server-side testing and rendering.

    Args:
        event_type: Event type name.
        bubbles: Whether the event bubbles.
        cancelable: Whether the event is cancelable.

    Attributes:
        type: Event type name.
        bubbles: Whether the event bubbles.
        cancelable: Whether the event is cancelable.
        target: Node the event was dispatched to, or ``None``.
        currentTarget: Node whose listener is processing the event, or
            ``None``.
        defaultPrevented: Whether ``preventDefault()`` was called.
        eventPhase: Current phase of the event flow.
        timeStamp: Creation time of the event in milliseconds.

    """

    def __init__(
        self,
        event_type: str,
        *,
        bubbles: bool = False,
        cancelable: bool = False,
    ) -> None:
        self._type: str = event_type
        self._bubbles: bool = bubbles
        self._cancelable: bool = cancelable
        self._default_prevented: bool = False
        self._event_phase: int = 0
        self._target: DOMNode | None = None
        self._current_target: DOMNode | None = None
        self._time_stamp: int = int(time.time() * 1000)
        self._propagation_stopped: bool = False

    @property
    def type(self) -> str:
        """Return the event type."""
        return self._type

    @property
    def bubbles(self) -> bool:
        """Return whether the event bubbles."""
        return self._bubbles

    @property
    def cancelable(self) -> bool:
        """Return whether the event is cancelable."""
        return self._cancelable

    @property
    def target(self) -> DOMNode | None:
        """Return the event target."""
        return self._target

    @property
    def currentTarget(self) -> DOMNode | None:
        """Return the current event target."""
        return self._current_target

    @property
    def defaultPrevented(self) -> bool:
        """Return whether ``preventDefault`` was called."""
        return self._default_prevented

    @property
    def eventPhase(self) -> int:
        """Return the current event phase."""
        return self._event_phase

    @property
    def timeStamp(self) -> int:
        """Return the event timestamp."""
        return self._time_stamp

    def preventDefault(self) -> None:
        """Prevent the default action if the event is cancelable.

        Returns:
            ``None``.

        """
        if self._cancelable:
            self._default_prevented = True

    def stopPropagation(self) -> None:
        """Stop event propagation.

        Returns:
            ``None``.

        """
        self._propagation_stopped = True

    def __getattr__(self, _: str) -> Any:
        return None


class VirtualDOMNode:
    """Virtual DOM node used for server-side rendering.

    Args:
        tag_name: Tag name or ``#text``/``#comment`` marker.
        node_type: DOM node type.
        text_content: Initial text content for text/comment nodes.
        namespace_uri: Namespace URI for element nodes; defaults to the
            HTML namespace, empty values normalize to ``None``, and
            text/comment nodes always use ``None``.

    Attributes:
        __webcompy_node__: Marker flag identifying framework-created
            nodes; always ``True`` on virtual nodes.
        __webcompy_prerendered_node__: Marker flag for nodes adopted from
            pre-rendered markup; always ``False`` on virtual nodes.
        nodeName: Uppercased tag name for HTML-namespace elements,
            exact-case tag name for other namespaces, or
            ``#text``/``#comment`` for text and comment nodes.
        namespaceURI: Namespace URI of this node, or ``None`` for
            text/comment nodes and empty-namespace elements.
        nodeType: DOM node type number.
        textContent: Concatenated descendant text content; assignment
            replaces all children of an element node.
        childNodes: Child nodes of this node.
        parentNode: Parent node, or ``None`` when unattached.
        isConnected: Whether the node is attached to a root document.

    """

    def __init__(
        self,
        tag_name: str,
        *,
        node_type: int = 1,
        text_content: str | None = None,
        namespace_uri: str | None = _HTML_NAMESPACE,
    ) -> None:
        self._tag_name: str = tag_name
        self._node_type: int = node_type
        self._text_content: str | None = text_content
        self._namespace_uri: str | None = (namespace_uri or None) if node_type == 1 else None
        self._attributes: dict[str, str | None] = {}
        self._children: list[DOMNode] = []
        self._event_listeners: list[tuple[str, Callable[..., Any]]] = []
        self._parent: DOMNode | None = None
        self._webcompy_node: bool = True
        self._webcompy_prerendered_node: bool = False
        self._dom_properties: dict[str, Any] = {}
        self._innerHTML: str | None = None
        self._lazy_inner_html: str | None = None

    def _ensure_children_materialized(self) -> None:
        raw = self._lazy_inner_html
        if raw is None:
            return
        self._lazy_inner_html = None
        if raw:
            parser = _LazyHTMLParser(self)
            parser.feed(raw)
            parser.close()

    @property
    def __webcompy_node__(self) -> bool:
        return self._webcompy_node

    @__webcompy_node__.setter
    def __webcompy_node__(self, value: bool) -> None:
        self._webcompy_node = value

    @property
    def __webcompy_prerendered_node__(self) -> bool:
        return self._webcompy_prerendered_node

    @__webcompy_prerendered_node__.setter
    def __webcompy_prerendered_node__(self, value: bool) -> None:
        self._webcompy_prerendered_node = value

    @property
    def nodeName(self) -> str:
        """Return the node name, preserving exact case outside the HTML namespace."""
        if self._node_type == 3:
            return "#text"
        if self._node_type == 8:
            return "#comment"
        if self._namespace_uri == _HTML_NAMESPACE:
            return self._tag_name.upper()
        return self._tag_name

    @property
    def nodeType(self) -> int:
        """Return the DOM node type."""
        return self._node_type

    @property
    def namespaceURI(self) -> str | None:
        """Return the namespace URI of this node."""
        return self._namespace_uri

    @property
    def textContent(self) -> str | None:
        """Return the concatenated text content."""
        if self._node_type == 1:
            self._ensure_children_materialized()
            parts: list[str] = []
            for child in self._children:
                if child.nodeType == 8:
                    continue
                text = child.textContent
                if text is not None:
                    parts.append(text)
            return "".join(parts) if parts else ""
        return self._text_content

    @textContent.setter
    def textContent(self, value: str | None) -> None:
        if self._node_type == 1:
            self._lazy_inner_html = None
            self._children.clear()
            if value is not None:
                child = type(self)("#text", node_type=3, text_content=value)
                child._parent = self
                self._children.append(child)
        else:
            self._text_content = value

    @property
    def childNodes(self) -> DOMNodeList:
        """Return the child node list."""
        self._ensure_children_materialized()
        return DOMNodeList(self._children)

    @property
    def parentNode(self) -> DOMNode | None:
        """Return the parent node."""
        return self._parent

    def appendChild(self, child: DOMNode) -> None:
        """Append ``child`` as the last child.

        Args:
            child: Node to append.

        Returns:
            ``None``.

        """
        self._ensure_children_materialized()
        child_v = _as_virtual(child)
        if child_v._parent is not None:
            child_v._parent.removeChild(child)
        child_v._parent = self
        self._children.append(child)

    def removeChild(self, child: DOMNode) -> None:
        """Remove ``child`` from this node.

        Args:
            child: Child to remove.

        Returns:
            ``None``.

        Raises:
            ValueError: If ``child`` is not a child of this node.

        """
        self._ensure_children_materialized()
        if child not in self._children:
            raise ValueError("Node is not a child of this element")
        self._children.remove(child)
        _as_virtual(child)._parent = None

    def insertBefore(self, new_node: DOMNode, ref_node: DOMNode) -> None:
        """Insert ``new_node`` before ``ref_node``.

        Args:
            new_node: Node to insert.
            ref_node: Reference child node.

        Returns:
            ``None``.

        Raises:
            ValueError: If ``ref_node`` is not a child of this node.

        """
        self._ensure_children_materialized()
        new_v = _as_virtual(new_node)
        if new_v._parent is not None:
            new_v._parent.removeChild(new_node)
        if ref_node not in self._children:
            raise ValueError("Reference node is not a child of this element")
        idx = self._children.index(ref_node)
        new_v._parent = self
        self._children.insert(idx, new_node)

    def replaceChild(self, new_node: DOMNode, old_node: DOMNode) -> None:
        """Replace ``old_node`` with ``new_node``.

        Args:
            new_node: Replacement node.
            old_node: Node to replace.

        Returns:
            ``None``.

        Raises:
            ValueError: If ``old_node`` is not a child of this node.

        """
        self._ensure_children_materialized()
        new_v = _as_virtual(new_node)
        old_v = _as_virtual(old_node)
        if new_v._parent is not None:
            new_v._parent.removeChild(new_node)
        if old_node not in self._children:
            raise ValueError("Node to replace is not a child of this element")
        idx = self._children.index(old_node)
        self._children[idx] = new_node
        new_v._parent = self
        old_v._parent = None

    def remove(self) -> None:
        """Remove this node from its parent.

        Returns:
            ``None``.

        """
        if self._parent is not None:
            self._parent.removeChild(self)

    @property
    def isConnected(self) -> bool:
        """Return whether the node is connected to the document."""
        node: DOMNode | None = self
        while node is not None:
            if getattr(node, "__webcompy_document_root__", False):
                return True
            node = node.parentNode
        return False

    def setAttribute(self, name: str, value: str | None) -> None:
        """Set attribute ``name`` to ``value``.

        Args:
            name: Attribute name.
            value: Attribute value or ``None`` for boolean attributes.

        Returns:
            ``None``.

        """
        self._attributes[name] = value

    def getAttribute(self, name: str) -> str | None:
        """Return the value of attribute ``name``.

        Args:
            name: Attribute name.

        Returns:
            Attribute value or ``None`` when not present.

        """
        return self._attributes.get(name)

    def removeAttribute(self, name: str) -> None:
        """Remove attribute ``name``.

        Args:
            name: Attribute name.

        Returns:
            ``None``.

        """
        self._attributes.pop(name, None)

    def hasAttribute(self, name: str) -> bool:
        """Return whether attribute ``name`` exists.

        Args:
            name: Attribute name.

        Returns:
            ``True`` if the attribute exists.

        """
        return name in self._attributes

    def getAttributeNames(self) -> list[str]:
        """Return a list of attribute names.

        Returns:
            Attribute name list.

        """
        return list(self._attributes.keys())

    def addEventListener(
        self,
        event_type: str,
        handler: Any,
        options_or_capture: Any = False,
    ) -> None:
        """Add an event listener.

        Args:
            event_type: Event type.
            handler: Event handler.
            options_or_capture: Options or capture flag.

        Returns:
            ``None``.

        """
        self._event_listeners.append((event_type, handler))

    def removeEventListener(
        self,
        event_type: str,
        handler: Any,
        options_or_capture: Any = False,
    ) -> None:
        """Remove an event listener.

        Args:
            event_type: Event type.
            handler: Event handler.
            options_or_capture: Options or capture flag.

        Returns:
            ``None``.

        """
        self._event_listeners = [(et, h) for et, h in self._event_listeners if not (et == event_type and h is handler)]

    def dispatchEvent(self, event: DOMEvent) -> bool:
        """Dispatch ``event`` to this node and its ancestors.

        Args:
            event: Event to dispatch.

        Returns:
            ``False`` when ``preventDefault`` was called.

        """
        # VirtualDOMNode and VirtualDOMEvent live in the same module, so
        # we directly access the event's private attributes (_target,
        # _propagation_stopped, etc.) to implement DOM-spec event phases.
        event_v = _as_virtual_event(event)
        event_v._target = self
        event_v._current_target = self
        event_v._event_phase = 2
        for et, handler in self._event_listeners:
            if et == event.type:
                handler(event)
        if not event_v._propagation_stopped and event.bubbles:
            event_v._event_phase = 3
            ancestor = self._parent
            while ancestor is not None:
                if event_v._propagation_stopped:
                    break
                ancestor_v = _as_virtual(ancestor)
                event_v._current_target = ancestor
                for et, handler in ancestor_v._event_listeners:
                    if et == event.type:
                        handler(event)
                ancestor = ancestor_v._parent
        event_v._event_phase = 0
        event_v._current_target = None
        return not event_v._default_prevented

    def __getattr__(self, name: str) -> Any:
        if name in self._dom_properties:
            return self._dom_properties[name]
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "innerHTML":
            object.__setattr__(self, "_innerHTML", value)
            return
        if name.startswith("_") or name in {
            "nodeName",
            "nodeType",
            "namespaceURI",
            "textContent",
            "childNodes",
            "firstChild",
            "lastChild",
            "parentNode",
            "attributes",
            "innerHTML",
            "outerHTML",
        }:
            object.__setattr__(self, name, value)
        else:
            self._dom_properties[name] = value

    def __getattribute__(self, name: str) -> Any:
        if name == "innerHTML":
            return object.__getattribute__(self, "_innerHTML")
        return object.__getattribute__(self, name)


def _as_virtual(node: DOMNode) -> VirtualDOMNode:
    if not isinstance(node, VirtualDOMNode):
        raise TypeError(f"Expected VirtualDOMNode, got {type(node).__name__}")
    return node


def _as_virtual_event(event: DOMEvent) -> VirtualDOMEvent:
    if not isinstance(event, VirtualDOMEvent):
        raise TypeError(f"Expected VirtualDOMEvent, got {type(event).__name__}")
    return event
