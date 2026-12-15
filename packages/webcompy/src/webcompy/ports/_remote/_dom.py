"""Shadow-DOM tree and JSONL patch generator for worker-hosted rendering."""

from __future__ import annotations

import asyncio
import contextlib
import itertools
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from webcompy.exception import WebComPyException
from webcompy.ports._dom import BoundingClientRect, DOMEvent, DOMNode, DOMNodeList, DOMPort
from webcompy.ports._remote._html_fragment import (
    ParsedComment,
    ParsedNode,
    ParsedText,
    matches_raw_html,
    parse_html_fragment,
    serialize_remote_children,
)
from webcompy.ports._remote._protocol import (
    EVENT_FLAG_AT_TARGET_ONLY,
    EVENT_FLAG_CAPTURE,
    EVENT_FLAG_PREVENT_DEFAULT,
    EVENT_FLAG_STOP_PROPAGATION,
    REFLECTED_PROPS,
    TARGET_BODY,
    TARGET_DOCUMENT,
    TARGET_HEAD,
    TARGET_WINDOW,
    make_patch_message,
    make_q_rect_message,
    op_add_listener,
    op_call,
    op_clear,
    op_create_comment,
    op_create_element,
    op_create_text,
    op_insert,
    op_remove,
    op_remove_listener,
    op_set_attr,
    op_set_prop,
    op_set_text,
    op_split_text,
    op_title,
)
from webcompy.ports._remote._selector import resolve_all, resolve_first

if TYPE_CHECKING:
    from webcompy.ports._remote._transport import RemoteTransport


@dataclass
class _RegisteredListener:
    handler_id: str
    target_id: str
    event_type: str
    capture: bool
    handler: Any


@dataclass
class _NodeObserver:
    on_connected: Callable[[], None]
    on_disconnected: Callable[[], None]
    on_attribute_changed: Callable[[str, str | None], None]
    observed_attributes: tuple[str, ...]


class _RemoteDataTransfer:
    def __init__(self, files: tuple[Any, ...], has_files: bool) -> None:
        self.files = files
        self.types = ("Files",) if (has_files or files) else ()


class RemoteDOMEvent:
    """In-worker ``DOMEvent`` representing inbound or locally dispatched events.

    Args:
        event_type: Event type string (e.g. ``"click"``, ``"input"``).
        bubbles: Whether the event propagates up through ancestor nodes.
        cancelable: Whether ``preventDefault()`` can cancel default actions.
        target: Node where the event originated, or ``None``.
        current_target: Node currently processing the active listener.
        payload: Optional inbound event fields exposed via attribute access.

    """

    def __init__(
        self,
        event_type: str,
        *,
        bubbles: bool = True,
        cancelable: bool = True,
        target: DOMNode | None = None,
        current_target: DOMNode | None = None,
        payload: Mapping[str, Any] | None = None,
    ) -> None:
        self._type = event_type
        self._bubbles = bubbles
        self._cancelable = cancelable
        self._target = target
        self._current_target = current_target
        self._default_prevented = False
        self._stopped = False
        self._event_phase = 2
        self._extras: dict[str, Any] = dict(payload) if payload is not None else {}
        raw_ts = self._extras.get("timeStamp")
        self._time_stamp = int(raw_ts) if isinstance(raw_ts, (int, float)) and not isinstance(raw_ts, bool) else 0
        raw_files = self._extras.get("files")
        if raw_files is not None and not isinstance(raw_files, (str, bytes)):
            self._files: tuple[Any, ...] = tuple(raw_files)
        else:
            self._files = ()
        self._has_files = bool(self._extras.get("has_files", bool(self._files)))
        if (self._files or self._has_files) and "dataTransfer" not in self._extras:
            self._extras["dataTransfer"] = _RemoteDataTransfer(self._files, self._has_files)

    def __getattr__(self, _: str) -> Any:
        if _ in self._extras:
            return self._extras[_]
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{_}'")

    @property
    def bubbles(self) -> bool:
        """Whether the event bubbles up through the shadow DOM tree."""
        return self._bubbles

    @property
    def cancelable(self) -> bool:
        """Whether the event can be canceled via :meth:`preventDefault`."""
        return self._cancelable

    @property
    def currentTarget(self) -> DOMNode | None:
        """Node whose listener is currently processing this event."""
        return self._current_target

    @property
    def defaultPrevented(self) -> bool:
        """Whether :meth:`preventDefault` has been called on a cancelable event."""
        return self._default_prevented

    @property
    def eventPhase(self) -> int:
        """Numeric DOM propagation phase constant."""
        return self._event_phase

    @property
    def files(self) -> tuple[Any, ...]:
        """Structured-cloned host JS ``File`` handles attached to ``change`` or ``drop``."""
        return self._files

    @property
    def has_files(self) -> bool:
        """Whether this event carries or signals dragged/selected files."""
        return self._has_files

    @property
    def target(self) -> DOMNode | None:
        """Originating DOM node, or ``None``."""
        return self._target

    @property
    def timeStamp(self) -> int:
        """Event timestamp in milliseconds."""
        return self._time_stamp

    @property
    def type(self) -> str:
        """Event type name (e.g. ``"click"``)."""
        return self._type

    def preventDefault(self) -> None:
        """Mark the event as default-prevented if cancelable."""
        if self._cancelable:
            self._default_prevented = True

    def stopPropagation(self) -> None:
        """Stop further local propagation of this event."""
        self._stopped = True


class RemoteDOMNode:
    """Shadow DOM node synchronized to the host renderer via UI IR JSONL opcodes.

    Args:
        port: Owning :class:`RemoteDOMPort`.
        node_id: Unique node identifier (worker or snapshot namespace).
        node_type: Numeric DOM node type (``1``, ``3``, ``8``, or ``9``).
        tag: Tag or marker name (e.g. ``"div"``, ``"#text"``, ``"#comment"``).
        text: Initial text content for text or comment nodes.
        attrs: Initial element attributes mapping.
        synthetic: When ``True``, node exists only in the local shadow tree
            (never emitting wire creation/removal instructions).
        inert: When ``True``, represents a host runtime element (such as
            ``<script>`` or ``<template>``) protected against mutations/removal.
        namespace: Optional foreign element namespace key (``"svg"`` or
            ``"math"``), or ``None`` for standard HTML elements.

    """

    def __init__(
        self,
        port: RemoteDOMPort,
        node_id: str,
        node_type: int,
        tag: str,
        *,
        text: str = "",
        attrs: Mapping[str, str] | None = None,
        synthetic: bool = False,
        inert: bool = False,
        namespace: str | None = None,
    ) -> None:
        object.__setattr__(self, "_port", port)
        object.__setattr__(self, "_id", node_id)
        object.__setattr__(self, "_node_type", node_type)
        object.__setattr__(
            self,
            "_tag",
            tag if (node_type == 1 and namespace is not None) else (tag.lower() if node_type == 1 else tag),
        )
        object.__setattr__(self, "_namespace", namespace)
        object.__setattr__(self, "_text", text)
        object.__setattr__(self, "_attrs", dict(attrs) if attrs is not None else {})
        object.__setattr__(self, "_props", {})
        object.__setattr__(self, "_children", [])
        object.__setattr__(self, "_parent", None)
        object.__setattr__(self, "_listeners", [])
        object.__setattr__(self, "_synthetic", synthetic)
        object.__setattr__(self, "_inert", bool(inert))
        object.__setattr__(self, "_wc_node", False)
        object.__setattr__(self, "_wc_prerendered", False)

    def _check_not_inert(self, action: str) -> None:
        if object.__getattribute__(self, "_inert"):
            raise WebComPyException(f"Cannot {action} on inert host node '{object.__getattribute__(self, '_id')}'")

    def _set_attr_silent(self, name: str, value: str | None) -> None:
        attrs: dict[str, str] = object.__getattribute__(self, "_attrs")
        if value is None:
            attrs.pop(name, None)
        else:
            attrs[name] = str(value)

    def __getattr__(self, name: str) -> Any:
        if name == "files":
            props: dict[str, Any] = object.__getattribute__(self, "_props")
            return props.get("files", ())
        if name in REFLECTED_PROPS:
            props = object.__getattribute__(self, "_props")
            if name in props:
                return props[name]
            attrs: dict[str, str] = object.__getattribute__(self, "_attrs")
            if name == "value":
                if "value" in attrs:
                    return attrs["value"]
                if object.__getattribute__(self, "_tag") == "textarea":
                    return self.textContent or ""
                return ""
            if name in ("checked", "disabled", "selected"):
                return name in attrs
            if name == "indeterminate":
                return False
            if name == "selectedIndex":
                return 0
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

    def __setattr__(self, name: str, value: Any) -> None:
        if name in REFLECTED_PROPS:
            self._check_not_inert(f"set property '{name}'")
            props: dict[str, Any] = object.__getattribute__(self, "_props")
            if name in props and props[name] == value and type(props[name]) is type(value):
                return
            props[name] = value
            if object.__getattribute__(self, "_node_type") == 1:
                in_seq = self._port._latest_input_seq.get(self._id) if name == "value" else None
                self._port.emit(op_set_prop(self._id, name, value, input_seq=in_seq))
            return
        object.__setattr__(self, name, value)

    def _sync_reflected_prop_silent(self, name: str, value: Any) -> None:
        if name == "files":
            self._props["files"] = () if value is None else tuple(value)
        elif name in REFLECTED_PROPS:
            self._props[name] = value

    @property
    def __webcompy_node__(self) -> bool:
        """Whether this node is managed by WebComPy."""
        return bool(self._wc_node)

    @__webcompy_node__.setter
    def __webcompy_node__(self, value: bool) -> None:
        object.__setattr__(self, "_wc_node", bool(value))

    @property
    def __webcompy_prerendered_node__(self) -> bool:
        """Whether this node was adopted from an SSR/SSG snapshot."""
        return bool(self._wc_prerendered)

    @__webcompy_prerendered_node__.setter
    def __webcompy_prerendered_node__(self, value: bool) -> None:
        object.__setattr__(self, "_wc_prerendered", bool(value))

    @property
    def nodeType(self) -> int:
        """Numeric DOM node type constant."""
        return self._node_type

    @property
    def nodeName(self) -> str:
        """Tag name for elements (uppercase for HTML), or DOM marker name."""
        if self._node_type == 1:
            if self._namespace is not None:
                return self._tag
            return self._tag.upper()
        return self._tag

    @property
    def tagName(self) -> str:
        """Element tag name matching :attr:`nodeName`."""
        return self.nodeName

    @property
    def parentNode(self) -> RemoteDOMNode | None:
        """Parent :class:`RemoteDOMNode` or ``None`` if detached."""
        return self._parent

    @property
    def childNodes(self) -> DOMNodeList:
        """Live :class:`DOMNodeList` view over child nodes."""
        return DOMNodeList(self._children)  # type: ignore[arg-type]

    @property
    def isConnected(self) -> bool:
        """Whether this node is connected under ``__head__`` or ``__body__``."""
        return self._port._is_node_connected(self)

    @property
    def textContent(self) -> str | None:
        """Plain text content of this node or concatenated descendant text."""
        if self._node_type in (3, 8):
            return self._text
        parts: list[str] = []
        stack: list[RemoteDOMNode] = list(reversed(self._children))
        while stack:
            cur = stack.pop()
            if cur._node_type == 3:
                parts.append(cur._text)
            elif cur._node_type == 1:
                stack.extend(reversed(cur._children))
        return "".join(parts)

    def _clear_children(self, action: str, *, emit_clear: bool) -> None:
        self._check_not_inert(action)
        stack: list[RemoteDOMNode] = list(self._children)
        while stack:
            cur = stack.pop()
            cur._check_not_inert("clear")
            stack.extend(cur._children)
        old_children = list(self._children)
        was_connected = self.isConnected
        self._children.clear()
        for child in old_children:
            child._parent = None
            if was_connected:
                self._port._notify_subtree_connectivity(child, connected=False)
            self._port._unregister_subtree(child)
        if emit_clear and not self._synthetic:
            self._port.emit(op_clear(self._id))

    @textContent.setter
    def textContent(self, value: str | None) -> None:
        self._check_not_inert("set textContent")
        text = "" if value is None else str(value)
        if self._node_type in (3, 8):
            self._text = text
            if not self._synthetic:
                self._port.emit(op_set_text(self._id, text))
            return
        self._clear_children("set textContent", emit_clear=(text == ""))
        if text != "":
            synthetic_text = RemoteDOMNode(
                self._port,
                f"{self._id}:tx",
                3,
                "#text",
                text=text,
                synthetic=True,
            )
            synthetic_text._parent = self
            self._children.append(synthetic_text)
            if not self._synthetic:
                self._port.emit(op_set_text(self._id, text))

    def _append_parsed_nodes(self, parent: RemoteDOMNode, nodes: Sequence[ParsedNode]) -> None:
        for item in nodes:
            if isinstance(item, ParsedText):
                parent.appendChild(self._port.create_text_node(item.text))
            elif isinstance(item, ParsedComment):
                parent.appendChild(self._port.create_comment(item.data))
            else:
                el: Any = self._port.create_element(item.tag, namespace=item.namespace)
                for attr_name, attr_val in item.attrs.items():
                    el.setAttribute(attr_name, attr_val)
                if item.children:
                    self._append_parsed_nodes(el, item.children)
                parent.appendChild(el)

    @property
    def innerHTML(self) -> str:
        """Serialized inner HTML string reconstructed from shadow child nodes."""
        if self._node_type != 1:
            return ""
        return serialize_remote_children(self._children, parent_tag=self._tag.lower())

    @innerHTML.setter
    def innerHTML(self, value: str | None) -> None:
        self._check_not_inert("set innerHTML")
        if self._node_type != 1:
            return
        self._clear_children("set innerHTML", emit_clear=True)
        markup = "" if value is None else str(value)
        if not markup:
            return
        parsed = parse_html_fragment(markup, initial_ns=self._namespace)
        self._append_parsed_nodes(self, parsed)

    def _matches_raw_html(self, value: str) -> bool:
        if self._node_type != 1:
            return False
        return matches_raw_html(self._children, value, initial_ns=self._namespace)

    def splitText(self, offset: int) -> RemoteDOMNode:
        """Split a text node at a UTF-16 code-unit offset and emit ``sp``.

        Args:
            offset: Non-negative UTF-16 code-unit offset within the node's text.

        Returns:
            Newly created trailing :class:`RemoteDOMNode` sibling.

        Raises:
            TypeError: If this node is not a text node or ``offset`` is not an
                ``int``.
            IndexError: If ``offset`` is outside ``[0, utf16_length]``.

        """
        if self._node_type != 3:
            raise TypeError("splitText() can only be called on text nodes")
        if isinstance(offset, bool) or not isinstance(offset, int):
            raise TypeError("splitText() offset must be an int")
        encoded = self._text.encode("utf-16-le", errors="surrogatepass")
        total_units = len(encoded) // 2
        if offset < 0 or offset > total_units:
            raise IndexError(f"splitText offset {offset} out of range [0, {total_units}]")
        byte_pos = offset * 2
        left = encoded[:byte_pos].decode("utf-16-le", errors="surrogatepass")
        right = encoded[byte_pos:].decode("utf-16-le", errors="surrogatepass")
        self._text = left

        new_id = self._port._next_node_id()
        trailing = RemoteDOMNode(self._port, new_id, 3, "#text", text=right, synthetic=self._synthetic)
        trailing.__webcompy_prerendered_node__ = self.__webcompy_prerendered_node__
        self._port._register_node(trailing)
        parent = self._parent
        if parent is not None:
            idx = parent._children.index(self)
            trailing._parent = parent
            parent._children.insert(idx + 1, trailing)
        if not self._synthetic:
            self._port.emit(op_split_text(self._id, new_id, offset))
        return trailing

    def appendChild(self, child: DOMNode) -> None:
        """Append ``child`` as the last child of this node.

        Args:
            child: Shadow DOM node to append or move.

        Raises:
            TypeError: If ``child`` is not a :class:`RemoteDOMNode`.

        """
        if not isinstance(child, RemoteDOMNode):
            raise TypeError("RemoteDOMNode child must be a RemoteDOMNode")
        self._check_not_inert("appendChild")
        child._check_not_inert("move")
        old_states = self._port._snapshot_connectivity(child)
        if child._parent is not None:
            with contextlib.suppress(ValueError):
                child._parent._children.remove(child)
        child._parent = self
        self._children.append(child)
        if not child._synthetic and not self._synthetic:
            self._port.emit(op_insert(self._id, child._id, None))
        self._port._flush_connectivity_diff(child, old_states)

    def insertBefore(self, new_node: DOMNode, ref_node: DOMNode) -> None:
        """Insert ``new_node`` immediately before ``ref_node``.

        Args:
            new_node: Shadow DOM node to insert or move.
            ref_node: Existing child reference node.

        Raises:
            TypeError: If either argument is not a :class:`RemoteDOMNode`.
            ValueError: If ``ref_node`` is not a child of this node.

        """
        if not isinstance(new_node, RemoteDOMNode) or not isinstance(ref_node, RemoteDOMNode):
            raise TypeError("RemoteDOMNode insertBefore expects RemoteDOMNode arguments")
        self._check_not_inert("insertBefore")
        new_node._check_not_inert("move")
        if ref_node not in self._children:
            raise ValueError("Reference node is not a child of target parent")
        if new_node is ref_node:
            return
        old_states = self._port._snapshot_connectivity(new_node)
        if new_node._parent is not None:
            with contextlib.suppress(ValueError):
                new_node._parent._children.remove(new_node)
        ref_idx = self._children.index(ref_node)
        new_node._parent = self
        self._children.insert(ref_idx, new_node)
        if not new_node._synthetic and not self._synthetic:
            before_id = None if ref_node._synthetic else ref_node._id
            self._port.emit(op_insert(self._id, new_node._id, before_id))
        self._port._flush_connectivity_diff(new_node, old_states)

    def removeChild(self, child: DOMNode) -> None:
        """Remove ``child`` permanently from this node's children.

        Args:
            child: Child :class:`RemoteDOMNode` to remove.

        Raises:
            TypeError: If ``child`` is not a :class:`RemoteDOMNode`.
            ValueError: If ``child`` is not a child of this node.

        """
        if not isinstance(child, RemoteDOMNode):
            raise TypeError("RemoteDOMNode removeChild expects a RemoteDOMNode")
        self._check_not_inert("removeChild")
        child._check_not_inert("remove")
        if child not in self._children:
            raise ValueError("Node to be removed is not a child of this node")
        was_connected = child.isConnected
        self._children.remove(child)
        child._parent = None
        if not child._synthetic and not self._synthetic:
            self._port.emit(op_remove(child._id))
        if was_connected:
            self._port._notify_subtree_connectivity(child, connected=False)
        self._port._unregister_subtree(child)

    def replaceChild(self, new_node: DOMNode, old_node: DOMNode) -> None:
        """Replace child ``old_node`` with ``new_node``.

        Args:
            new_node: Replacement :class:`RemoteDOMNode`.
            old_node: Existing child :class:`RemoteDOMNode` to replace.

        Raises:
            TypeError: If either argument is not a :class:`RemoteDOMNode`.
            ValueError: If ``old_node`` is not a child of this node.

        """
        if not isinstance(new_node, RemoteDOMNode) or not isinstance(old_node, RemoteDOMNode):
            raise TypeError("RemoteDOMNode replaceChild expects RemoteDOMNode arguments")
        self._check_not_inert("replaceChild")
        old_node._check_not_inert("replace")
        new_node._check_not_inert("move")
        if old_node not in self._children:
            raise ValueError("Node to be replaced is not a child of this node")
        if new_node is old_node:
            return
        old_states = self._port._snapshot_connectivity(new_node)
        was_old_connected = old_node.isConnected
        if new_node._parent is not None:
            with contextlib.suppress(ValueError):
                new_node._parent._children.remove(new_node)
        old_idx = self._children.index(old_node)
        new_node._parent = self
        self._children.insert(old_idx, new_node)
        if not new_node._synthetic and not self._synthetic:
            before_id = None if old_node._synthetic else old_node._id
            self._port.emit(op_insert(self._id, new_node._id, before_id))
        self._children.remove(old_node)
        old_node._parent = None
        if not old_node._synthetic and not self._synthetic:
            self._port.emit(op_remove(old_node._id))
        self._port._flush_connectivity_diff(new_node, old_states)
        if was_old_connected:
            self._port._notify_subtree_connectivity(old_node, connected=False)
        self._port._unregister_subtree(old_node)

    def remove(self) -> None:
        """Detach and remove this node from its parent if currently attached."""
        self._check_not_inert("remove")
        parent = self._parent
        if parent is not None:
            parent.removeChild(self)

    def setAttribute(self, name: str, value: str | None) -> None:
        """Set or remove an element attribute and emit ``at``.

        Args:
            name: Attribute name.
            value: Attribute string value, or ``None`` to remove.

        """
        self._check_not_inert("modify attributes")
        if value is None:
            self.removeAttribute(name)
            return
        str_val = str(value)
        prev = self._attrs.get(name)
        self._attrs[name] = str_val
        if not self._synthetic:
            self._port.emit(op_set_attr(self._id, name, str_val))
        if prev != str_val:
            self._port._notify_attribute_changed(self, name, str_val)

    def getAttribute(self, name: str) -> str | None:
        """Return an attribute value, or ``None`` if unset.

        Args:
            name: Attribute name.

        Returns:
            Attribute value string or ``None``.

        """
        return self._attrs.get(name)

    def removeAttribute(self, name: str) -> None:
        """Remove an attribute from this element and emit ``at`` with ``None``.

        Args:
            name: Attribute name.

        """
        self._check_not_inert("modify attributes")
        existed = name in self._attrs
        self._attrs.pop(name, None)
        if not self._synthetic:
            self._port.emit(op_set_attr(self._id, name, None))
        if existed:
            self._port._notify_attribute_changed(self, name, None)

    def hasAttribute(self, name: str) -> bool:
        """Return whether an attribute is present on this element.

        Args:
            name: Attribute name.

        Returns:
            ``True`` when the attribute is set.

        """
        return name in self._attrs

    def getAttributeNames(self) -> list[str]:
        """Return all attribute names currently present on this element.

        Returns:
            List of attribute name strings.

        """
        return list(self._attrs.keys())

    def addEventListener(
        self,
        event_type: str,
        handler: Any,
        options_or_capture: Any = False,
    ) -> None:
        """Register an event listener on this node and emit ``on``.

        Automatically sets ``EVENT_FLAG_PREVENT_DEFAULT`` for ``"dragover"``
        and ``"drop"`` listeners so the host renderer calls
        ``event.preventDefault()`` synchronously during native DOM dispatch.

        Args:
            event_type: DOM event type name.
            handler: Listener callback.
            options_or_capture: Boolean capture flag or mapping of listener options.

        """
        self._check_not_inert("add event listeners")
        flags = _parse_listener_flags(options_or_capture)
        if getattr(handler, "__webcompy_at_target_only__", False):
            flags |= EVENT_FLAG_AT_TARGET_ONLY
        if getattr(handler, "__webcompy_stop_propagation__", False):
            flags |= EVENT_FLAG_STOP_PROPAGATION
        capture = bool(flags & EVENT_FLAG_CAPTURE)
        if event_type == "click" and self._tag == "a" and self.hasAttribute("webcompy-routerlink"):
            flags |= EVENT_FLAG_PREVENT_DEFAULT
        if event_type in ("dragover", "drop"):
            flags |= EVENT_FLAG_PREVENT_DEFAULT
        capture_props = _capture_props_for(self._tag, event_type)
        prevent_keys = getattr(handler, "__webcompy_prevent_keys__", None)
        entry = self._port._register_listener(
            self._id,
            event_type,
            handler,
            capture=capture,
            flags=flags,
            capture_props=capture_props,
            prevent_keys=prevent_keys,
        )
        self._listeners.append(entry)

    def removeEventListener(
        self,
        event_type: str,
        handler: Any,
        options_or_capture: Any = False,
    ) -> None:
        """Remove a matching event listener from this node and emit ``off``.

        Args:
            event_type: Registered DOM event type name.
            handler: Previously registered listener callback.
            options_or_capture: Boolean capture flag or mapping matching registration.

        """
        capture = bool(_parse_listener_flags(options_or_capture) & EVENT_FLAG_CAPTURE)
        for idx, entry in enumerate(self._listeners):
            if entry.event_type == event_type and entry.handler == handler and entry.capture == capture:
                self._listeners.pop(idx)
                self._port._unregister_listener(entry.handler_id)
                return

    def dispatchEvent(self, event: DOMEvent) -> bool:
        """Dispatch ``event`` synchronously across shadow capture and bubble phases.

        Args:
            event: :class:`DOMEvent` instance to dispatch.

        Returns:
            ``False`` if ``preventDefault()`` was called on a cancelable event,
            otherwise ``True``.

        """
        path: list[RemoteDOMNode] = []
        cur: RemoteDOMNode | None = self._parent
        while cur is not None:
            path.append(cur)
            cur = cur._parent
        ancestors = list(reversed(path))
        stopped = False

        if isinstance(event, RemoteDOMEvent):
            if event._target is None:
                event._target = self
            event._event_phase = 1
        for ancestor in ancestors:
            if stopped:
                break
            stopped = self._invoke_listeners(ancestor, event, capture=True)

        if not stopped:
            if isinstance(event, RemoteDOMEvent):
                event._event_phase = 2
            stopped = self._invoke_listeners(self, event, capture=True)
        if not stopped:
            stopped = self._invoke_listeners(self, event, capture=False)

        if event.bubbles and not stopped:
            if isinstance(event, RemoteDOMEvent):
                event._event_phase = 3
            for ancestor in reversed(ancestors):
                if stopped:
                    break
                stopped = self._invoke_listeners(ancestor, event, capture=False)

        return not bool(event.defaultPrevented)

    def _invoke_listeners(self, node: RemoteDOMNode, event: DOMEvent, *, capture: bool) -> bool:
        if isinstance(event, RemoteDOMEvent):
            event._current_target = node
        for entry in list(node._listeners):
            if entry.event_type == event.type and entry.capture == capture:
                entry.handler(event)
                if isinstance(event, RemoteDOMEvent) and event._stopped:
                    return True
        return False

    def focus(self) -> None:
        """Emit an imperative ``call`` instruction invoking ``focus()`` on the host node."""
        self._check_not_inert("focus")
        self._port._active_element = self
        if not self._synthetic:
            self._port.emit(op_call(self._id, "focus"))

    def blur(self) -> None:
        """Emit an imperative ``call`` instruction invoking ``blur()`` on the host node."""
        self._check_not_inert("blur")
        if self._port._active_element is self:
            self._port._active_element = None
        if not self._synthetic:
            self._port.emit(op_call(self._id, "blur"))

    def click(self) -> None:
        """Emit an imperative ``call`` instruction invoking ``click()`` on the host node."""
        self._check_not_inert("click")
        if not self._synthetic:
            self._port.emit(op_call(self._id, "click"))

    def scrollIntoView(self, *args: Any) -> None:
        """Emit an imperative ``call`` instruction invoking ``scrollIntoView()`` on the host node.

        Args:
            *args: Optional positional options forwarded to ``scrollIntoView``.

        """
        self._check_not_inert("scrollIntoView")
        if not self._synthetic:
            self._port.emit(op_call(self._id, "scrollIntoView", args))


def _parse_listener_flags(options_or_capture: Any) -> int:
    if isinstance(options_or_capture, bool):
        return EVENT_FLAG_CAPTURE if options_or_capture else 0
    if isinstance(options_or_capture, Mapping):
        flags = 0
        if options_or_capture.get("capture"):
            flags |= EVENT_FLAG_CAPTURE
        if options_or_capture.get("preventDefault") or options_or_capture.get("prevent_default"):
            flags |= EVENT_FLAG_PREVENT_DEFAULT
        if options_or_capture.get("stopPropagation") or options_or_capture.get("stop_propagation"):
            flags |= EVENT_FLAG_STOP_PROPAGATION
        if options_or_capture.get("at_target_only") or options_or_capture.get("atTargetOnly"):
            flags |= EVENT_FLAG_AT_TARGET_ONLY
        return flags
    return 0


def _capture_props_for(tag: str, event_type: str) -> list[str]:
    if event_type not in ("input", "change"):
        return []
    if tag == "input":
        return ["value", "checked"]
    if tag == "textarea":
        return ["value"]
    if tag == "select":
        return ["value", "selectedIndex"]
    return []


class RemoteDOMPort(DOMPort):
    """``DOMPort`` maintaining an in-worker shadow DOM and flushing JSONL patches.

    Args:
        transport: :class:`RemoteTransport` receiving batched ``patch`` envelopes.

    """

    def __init__(self, transport: RemoteTransport) -> None:
        self._transport = transport
        self._node_counter = itertools.count(1)
        self._snapshot_counter = itertools.count(1)
        self._handler_counter = itertools.count(1)
        self._batch_counter = itertools.count(1)
        self._nodes: dict[str, RemoteDOMNode] = {}
        self._listeners_by_hid: dict[str, _RegisteredListener] = {}
        self._observers_by_node: dict[int, tuple[RemoteDOMNode, list[_NodeObserver]]] = {}
        self._pending_ops: list[list[Any]] = []
        self._flush_handle: asyncio.Handle | None = None
        self._disposed = False
        self._rect_seq = itertools.count(1)
        self._rect_queries: dict[int, asyncio.Future[BoundingClientRect]] = {}
        self._active_element: RemoteDOMNode | None = None
        self._latest_input_seq: dict[str, int] = {}

        self._doc = RemoteDOMNode(self, TARGET_DOCUMENT, 9, "#document")
        self._head = RemoteDOMNode(self, TARGET_HEAD, 1, "head")
        self._body = RemoteDOMNode(self, TARGET_BODY, 1, "body")
        self._head._parent = self._doc
        self._body._parent = self._doc
        self._doc._children.extend([self._head, self._body])
        self._nodes[TARGET_DOCUMENT] = self._doc
        self._nodes[TARGET_HEAD] = self._head
        self._nodes[TARGET_BODY] = self._body

    @property
    def active_element(self) -> RemoteDOMNode | None:
        """Return the shadow DOM node last reported or focused as ``document.activeElement``."""
        return self._active_element

    def _next_node_id(self) -> str:
        return f"w{next(self._node_counter)}"

    def _next_snapshot_id(self) -> str:
        return f"s{next(self._snapshot_counter)}"

    def _register_node(self, node: RemoteDOMNode) -> None:
        if not node._synthetic:
            self._nodes[node._id] = node

    def _unregister_subtree(self, node: RemoteDOMNode) -> None:
        if self._active_element is node:
            self._active_element = None
        if not node._synthetic:
            self._nodes.pop(node._id, None)
            self._latest_input_seq.pop(node._id, None)
        for listener in node._listeners:
            self._listeners_by_hid.pop(listener.handler_id, None)
        node._listeners.clear()
        for child in node._children:
            self._unregister_subtree(child)

    def _is_node_connected(self, node: RemoteDOMNode) -> bool:
        cur: RemoteDOMNode | None = node
        while cur is not None:
            if cur is self._head or cur is self._body:
                return True
            cur = cur._parent
        return False

    def _snapshot_connectivity(self, node: RemoteDOMNode) -> dict[int, bool]:
        if not self._observers_by_node:
            return {}
        states: dict[int, bool] = {}
        stack = [node]
        while stack:
            cur = stack.pop()
            if id(cur) in self._observers_by_node:
                states[id(cur)] = cur.isConnected
            stack.extend(cur._children)
        return states

    def _flush_connectivity_diff(self, node: RemoteDOMNode, old_states: dict[int, bool]) -> None:
        if not self._observers_by_node:
            return
        stack = [node]
        while stack:
            cur = stack.pop()
            entry = self._observers_by_node.get(id(cur))
            if entry is not None:
                prev = old_states.get(id(cur), False)
                now = cur.isConnected
                if now and not prev:
                    for obs in list(entry[1]):
                        obs.on_connected()
                elif prev and not now:
                    for obs in list(entry[1]):
                        obs.on_disconnected()
            stack.extend(cur._children)

    def _notify_subtree_connectivity(self, node: RemoteDOMNode, *, connected: bool) -> None:
        if not self._observers_by_node:
            return
        stack = [node]
        while stack:
            cur = stack.pop()
            entry = self._observers_by_node.get(id(cur))
            if entry is not None:
                for obs in list(entry[1]):
                    if connected:
                        obs.on_connected()
                    else:
                        obs.on_disconnected()
            stack.extend(cur._children)

    def _notify_attribute_changed(self, node: RemoteDOMNode, name: str, value: str | None) -> None:
        entry = self._observers_by_node.get(id(node))
        if entry is None:
            return
        for obs in list(entry[1]):
            if name in obs.observed_attributes:
                obs.on_attribute_changed(name, value)

    def _attach_node_observer(
        self,
        node: RemoteDOMNode,
        *,
        observed_attributes: tuple[str, ...],
        on_connected: Callable[[], None],
        on_disconnected: Callable[[], None],
        on_attribute_changed: Callable[[str, str | None], None],
    ) -> Callable[[], None]:
        observer = _NodeObserver(
            on_connected=on_connected,
            on_disconnected=on_disconnected,
            on_attribute_changed=on_attribute_changed,
            observed_attributes=observed_attributes,
        )
        key = id(node)
        bucket = self._observers_by_node.get(key)
        if bucket is None:
            bucket = (node, [])
            self._observers_by_node[key] = bucket
        bucket[1].append(observer)

        def _detach() -> None:
            current = self._observers_by_node.get(key)
            if current is None:
                return
            with contextlib.suppress(ValueError):
                current[1].remove(observer)
            if not current[1]:
                self._observers_by_node.pop(key, None)

        return _detach

    def _register_listener(
        self,
        target_id: str,
        event_type: str,
        handler: Any,
        *,
        capture: bool,
        flags: int,
        capture_props: Sequence[str],
        prevent_keys: Sequence[Mapping[str, Any]] | None = None,
    ) -> _RegisteredListener:
        hid = f"h{next(self._handler_counter)}"
        entry = _RegisteredListener(
            handler_id=hid,
            target_id=target_id,
            event_type=event_type,
            capture=capture,
            handler=handler,
        )
        self._listeners_by_hid[hid] = entry
        self.emit(op_add_listener(target_id, event_type, flags, hid, capture_props, prevent_keys=prevent_keys))
        return entry

    def _unregister_listener(self, hid: str) -> None:
        entry = self._listeners_by_hid.pop(hid, None)
        if entry is None:
            return
        self.emit(op_remove_listener(entry.target_id, entry.event_type, entry.handler_id))

    def emit(self, op: list[Any]) -> None:
        """Buffer an outbound UI IR operation and schedule microtask batch flushing.

        Args:
            op: UI IR instruction list whose opcode is in ``VALID_OPCODES``.

        """
        if self._disposed:
            return
        self._pending_ops.append(op)
        if self._flush_handle is None:
            with contextlib.suppress(RuntimeError):
                loop = asyncio.get_running_loop()
                self._flush_handle = loop.call_soon(self.flush)

    def emit_front(self, op: list[Any]) -> None:
        """Buffer an outbound UI IR operation at the front of the current batch.

        Args:
            op: UI IR instruction list whose opcode is in ``VALID_OPCODES``.

        """
        if self._disposed:
            return
        self._pending_ops.insert(0, op)
        if self._flush_handle is None:
            with contextlib.suppress(RuntimeError):
                loop = asyncio.get_running_loop()
                self._flush_handle = loop.call_soon(self.flush)

    def flush(self) -> None:
        """Flush all pending UI IR operations immediately as one JSONL ``patch`` batch."""
        if self._flush_handle is not None:
            self._flush_handle.cancel()
            self._flush_handle = None
        if not self._pending_ops or self._disposed:
            return
        ops = self._pending_ops[:]
        self._pending_ops.clear()
        batch_id = next(self._batch_counter)
        self._transport.send_control(make_patch_message(batch_id, ops))

    def load_snapshot(
        self,
        snapshot: Mapping[str, Any] | None,
        *,
        head_snapshot: Sequence[Mapping[str, Any]] = (),
        hydration_data: str | None = None,
    ) -> None:
        """Populate the shadow ``_head`` and ``_body`` trees from a DOM snapshot.

        Args:
            snapshot: Root mount subtree snapshot mapping (or ``body`` wrapper),
                or ``None`` when no SSR markup exists.
            head_snapshot: Sequence of snapshot node mappings inside ``<head>``.
            hydration_data: Optional JSON string for `#__webcompy_data__` transfer
                when delivered outside the inline DOM snapshot.

        """
        for old_head_child in list(self._head._children):
            old_head_child._parent = None
            self._unregister_subtree(old_head_child)
        self._head._children.clear()

        for old_body_child in list(self._body._children):
            old_body_child._parent = None
            self._unregister_subtree(old_body_child)
        self._body._children.clear()

        for item in head_snapshot:
            node = self._build_snapshot_node(item)
            if node is not None:
                node._parent = self._head
                self._head._children.append(node)

        if snapshot is not None:
            root_tag = str(snapshot.get("tag", "")).lower()
            if root_tag == "body":
                raw_attrs = snapshot.get("attrs")
                if isinstance(raw_attrs, Mapping):
                    for k, v in raw_attrs.items():
                        self._body._attrs[str(k)] = "" if v is None else str(v)
                self._body.__webcompy_prerendered_node__ = True
                for child_spec in snapshot.get("children", ()):
                    if isinstance(child_spec, Mapping):
                        child_node = self._build_snapshot_node(child_spec)
                        if child_node is not None:
                            child_node._parent = self._body
                            self._body._children.append(child_node)
            else:
                mount_node = self._build_snapshot_node(snapshot)
                if mount_node is not None:
                    mount_node._parent = self._body
                    self._body._children.append(mount_node)

        if hydration_data is not None:
            existing_hydration = self.get_element_by_id("__webcompy_data__")
            if existing_hydration is None:
                script_node = RemoteDOMNode(
                    self,
                    self._next_snapshot_id(),
                    1,
                    "script",
                    attrs={"id": "__webcompy_data__", "type": "application/json"},
                    synthetic=True,
                )
                script_node.__webcompy_prerendered_node__ = True
                text_child = RemoteDOMNode(
                    self,
                    f"{script_node._id}:tx",
                    3,
                    "#text",
                    text=hydration_data,
                    synthetic=True,
                )
                text_child._parent = script_node
                script_node._children.append(text_child)
                script_node._parent = self._body
                self._body._children.append(script_node)
            elif isinstance(existing_hydration, RemoteDOMNode) and not existing_hydration._children:
                text_child = RemoteDOMNode(
                    self,
                    f"{existing_hydration._id}:tx",
                    3,
                    "#text",
                    text=hydration_data,
                    synthetic=True,
                )
                text_child.__webcompy_prerendered_node__ = True
                text_child._parent = existing_hydration
                existing_hydration._children.append(text_child)

    def _build_snapshot_node(
        self,
        spec: Mapping[str, Any],
        *,
        parent_ns: str | None = None,
    ) -> RemoteDOMNode | None:
        raw_t = spec.get("t", 1)
        node_type = int(raw_t) if isinstance(raw_t, (int, float)) and not isinstance(raw_t, bool) else 1
        raw_id = spec.get("id")
        node_id = str(raw_id) if isinstance(raw_id, str) and raw_id else self._next_snapshot_id()

        if node_type == 3:
            text_node = RemoteDOMNode(self, node_id, 3, "#text", text=str(spec.get("text", "")))
            text_node.__webcompy_prerendered_node__ = True
            self._register_node(text_node)
            return text_node
        if node_type == 8:
            comment_node = RemoteDOMNode(self, node_id, 8, "#comment", text=str(spec.get("text", "")))
            comment_node.__webcompy_prerendered_node__ = True
            self._register_node(comment_node)
            return comment_node
        if node_type != 1:
            return None

        raw_tag = str(spec.get("tag", "div"))
        tag_lower = raw_tag.lower()
        if tag_lower == "svg":
            node_ns: str | None = "svg"
            child_ns: str | None = "svg"
            stored_tag = "svg"
        elif tag_lower == "math":
            node_ns = "math"
            child_ns = "math"
            stored_tag = "math"
        elif parent_ns == "svg":
            node_ns = "svg"
            child_ns = None if tag_lower == "foreignobject" else "svg"
            stored_tag = raw_tag
        elif parent_ns == "math":
            node_ns = "math"
            child_ns = "math"
            stored_tag = tag_lower
        else:
            node_ns = None
            child_ns = None
            stored_tag = tag_lower

        raw_attrs = spec.get("attrs")
        attrs: dict[str, str] = {}
        if isinstance(raw_attrs, Mapping):
            for k, v in raw_attrs.items():
                attrs[str(k)] = "" if v is None else str(v)
        el = RemoteDOMNode(
            self,
            node_id,
            1,
            stored_tag,
            attrs=attrs,
            inert=bool(spec.get("inert", False)),
            namespace=node_ns,
        )
        el.__webcompy_prerendered_node__ = True
        self._register_node(el)

        raw_children = spec.get("children")
        if isinstance(raw_children, Sequence) and not isinstance(raw_children, (str, bytes)):
            for child_spec in raw_children:
                if isinstance(child_spec, Mapping):
                    child = self._build_snapshot_node(child_spec, parent_ns=child_ns)
                    if child is not None:
                        child._parent = el
                        el._children.append(child)
        if not el._children and spec.get("text") is not None:
            inline_text = str(spec.get("text", ""))
            if inline_text:
                text_child = RemoteDOMNode(
                    self,
                    f"{node_id}:tx",
                    3,
                    "#text",
                    text=inline_text,
                    synthetic=True,
                )
                text_child.__webcompy_prerendered_node__ = True
                text_child._parent = el
                el._children.append(text_child)
        return el

    def dispatch_event(
        self,
        hid: str,
        nid: str | None,
        ev_payload: Mapping[str, Any] | None = None,
        *,
        target_id: str | None = None,
    ) -> None:
        """Dispatch an inbound ``ev`` event payload to the registered listener and flush.

        Args:
            hid: Handler correlation identifier emitted by ``on``.
            nid: Target identifier where the listener was registered.
            ev_payload: Inbound event dictionary containing event fields and any
                captured host form properties.
            target_id: Optional actual ``event.target`` node identifier (e.g.
                for delegated document/window listeners).

        """
        entry = self._listeners_by_hid.get(hid)
        if entry is None:
            return
        payload = dict(ev_payload) if ev_payload is not None else {}
        resolved_target = self._nodes.get(target_id) if target_id else None
        resolved_current = self._nodes.get(nid) if nid else self._nodes.get(entry.target_id)
        if resolved_target is None and resolved_current is not None and resolved_current._node_type == 1:
            resolved_target = resolved_current

        if resolved_target is not None:
            for prop in ("value", "checked", "disabled", "selected", "indeterminate", "selectedIndex", "files"):
                if prop in payload:
                    resolved_target._sync_reflected_prop_silent(prop, payload[prop])
            raw_in_seq = payload.get("input_seq")
            if isinstance(raw_in_seq, int) and not isinstance(raw_in_seq, bool):
                prev_seq = self._latest_input_seq.get(resolved_target._id, 0)
                if raw_in_seq > prev_seq:
                    self._latest_input_seq[resolved_target._id] = raw_in_seq

        ev_type = str(payload.get("type", entry.event_type))
        if "active_element_id" in payload:
            raw_active_id = payload.get("active_element_id")
            self._active_element = self._nodes.get(str(raw_active_id)) if raw_active_id else None
        elif ev_type == "focus" and resolved_target is not None:
            self._active_element = resolved_target
        event = RemoteDOMEvent(
            ev_type,
            bubbles=bool(payload.get("bubbles", True)),
            cancelable=bool(payload.get("cancelable", True)),
            target=resolved_target,
            current_target=resolved_current,
            payload=payload,
        )
        try:
            entry.handler(event)
        finally:
            self.flush()

    def _add_window_event_listener(self, event_type: str, handler: Any) -> Callable[[], None]:
        prevent_keys = getattr(handler, "__webcompy_prevent_keys__", None)
        entry = self._register_listener(
            TARGET_WINDOW,
            event_type,
            handler,
            capture=False,
            flags=0,
            capture_props=(),
            prevent_keys=prevent_keys,
        )

        def _remove() -> None:
            self._unregister_listener(entry.handler_id)

        return _remove

    def _create_static_element(
        self,
        tag: str,
        attrs: dict[str, str | None],
        *,
        static_spec: Any,
        belonging_component: str = "",
    ) -> DOMNode | None:
        return None

    def create_element(self, tag: str, *, namespace: str | None = None) -> DOMNode:
        """Create a shadow DOM element node and emit ``cr``.

        Args:
            tag: Element tag name.
            namespace: Optional foreign element namespace key (``"svg"`` or
                ``"math"``), defaulting automatically when ``tag`` is
                ``svg`` or ``math``.

        Returns:
            New :class:`RemoteDOMNode` element.

        """
        node_id = self._next_node_id()
        raw_tag = tag.strip()
        tag_lower = raw_tag.lower()
        resolved_ns = namespace
        if resolved_ns is None:
            if tag_lower == "svg":
                resolved_ns = "svg"
            elif tag_lower == "math":
                resolved_ns = "math"
        stored_tag = raw_tag if resolved_ns is not None else tag_lower
        node = RemoteDOMNode(self, node_id, 1, stored_tag, namespace=resolved_ns)
        self._register_node(node)
        self.emit(op_create_element(node_id, stored_tag, namespace=resolved_ns))
        return node

    def create_text_node(self, text: str) -> DOMNode:
        """Create a shadow DOM text node and emit ``ct``.

        Args:
            text: Initial text string.

        Returns:
            New :class:`RemoteDOMNode` text node.

        """
        node_id = self._next_node_id()
        node = RemoteDOMNode(self, node_id, 3, "#text", text=text)
        self._register_node(node)
        self.emit(op_create_text(node_id, text))
        return node

    def create_comment(self, data: str) -> DOMNode:
        """Create a shadow DOM comment node and emit ``cc``.

        Args:
            data: Comment data string.

        Returns:
            New :class:`RemoteDOMNode` comment node.

        """
        node_id = self._next_node_id()
        node = RemoteDOMNode(self, node_id, 8, "#comment", text=data)
        self._register_node(node)
        self.emit(op_create_comment(node_id, data))
        return node

    def query_selector(self, selector: str) -> DOMNode | None:
        """Find the first element in the shadow document matching ``selector``.

        Args:
            selector: CSS selector string from the supported core subset.

        Returns:
            First matching :class:`RemoteDOMNode`, or ``None``.

        """
        return resolve_first(self._doc, selector)  # type: ignore[arg-type]

    def query_selector_all(
        self,
        selector: str,
        *,
        root: DOMNode | None = None,
    ) -> list[DOMNode]:
        """Find all elements matching ``selector`` within ``root`` or the document.

        Args:
            selector: CSS selector string from the supported core subset.
            root: Optional subtree root node; defaults to the shadow document.

        Returns:
            List of matching :class:`RemoteDOMNode` instances in document order.

        """
        scope: DOMNode = root if root is not None else self._doc  # type: ignore[assignment]
        return resolve_all(scope, selector)

    def get_element_by_id(self, element_id: str) -> DOMNode | None:
        """Return the first shadow element whose ``id`` attribute equals ``element_id``.

        Args:
            element_id: Element ``id`` attribute value.

        Returns:
            Matching :class:`RemoteDOMNode`, or ``None``.

        """
        stack: list[RemoteDOMNode] = list(reversed(self._doc._children))
        while stack:
            cur = stack.pop()
            if cur._node_type == 1:
                if cur.getAttribute("id") == element_id:
                    return cur
                stack.extend(reversed(cur._children))
        return None

    def set_title(self, title: str) -> None:
        """Emit a ``title`` opcode updating ``document.title``.

        Args:
            title: Document title string.

        """
        self.emit(op_title(title))

    def add_document_event_listener(
        self,
        event_type: str,
        handler: Any,
        *,
        capture: bool = False,
    ) -> Callable[[], None]:
        """Register a listener on ``"__doc__"`` and return an unsubscribe cleanup.

        Args:
            event_type: DOM event name (e.g. ``"click"``, ``"keydown"``).
            handler: Callback invoked when the host relays an ``ev`` message.
            capture: Whether to register for capture phase.

        Returns:
            Cleanup callable emitting ``off`` for the listener.

        """
        flags = EVENT_FLAG_CAPTURE if capture else 0
        prevent_keys = getattr(handler, "__webcompy_prevent_keys__", None)
        entry = self._register_listener(
            TARGET_DOCUMENT,
            event_type,
            handler,
            capture=capture,
            flags=flags,
            capture_props=(),
            prevent_keys=prevent_keys,
        )

        def _remove() -> None:
            self._unregister_listener(entry.handler_id)

        return _remove

    def create_event(
        self,
        event_type: str,
        *,
        bubbles: bool = False,
        cancelable: bool = False,
    ) -> DOMEvent:
        """Create an in-worker :class:`RemoteDOMEvent` for synthetic dispatch.

        Args:
            event_type: Event type name.
            bubbles: Whether the event bubbles.
            cancelable: Whether the event can be canceled.

        Returns:
            New :class:`RemoteDOMEvent`.

        """
        return RemoteDOMEvent(event_type, bubbles=bubbles, cancelable=cancelable)

    async def query_bounding_client_rect(self, node: DOMNode) -> BoundingClientRect:
        """Query the live ``getBoundingClientRect()`` metrics of ``node``.

        Args:
            node: Target shadow DOM node.

        Returns:
            Dictionary with DOMRect numeric geometry fields.

        Raises:
            WebComPyException: If the port is disposed or ``node`` is invalid.

        """
        if self._disposed:
            raise WebComPyException("RemoteDOMPort is disposed")
        if not isinstance(node, RemoteDOMNode):
            raise WebComPyException("query_bounding_client_rect requires a RemoteDOMNode")
        if node._synthetic:
            return {
                "x": 0.0,
                "y": 0.0,
                "width": 0.0,
                "height": 0.0,
                "top": 0.0,
                "right": 0.0,
                "bottom": 0.0,
                "left": 0.0,
            }
        self.flush()
        req_id = next(self._rect_seq)
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[BoundingClientRect] = loop.create_future()
        self._rect_queries[req_id] = fut
        try:
            self._transport.send_control(make_q_rect_message(req_id, node._id))
            return await fut
        finally:
            self._rect_queries.pop(req_id, None)

    def resolve_rect_query(self, req_id: int, rect: Mapping[str, Any] | None) -> None:
        """Resolve an in-flight bounding-client-rect query from ``q_rect_res``.

        Args:
            req_id: Query request identifier returned by ``q_rect``.
            rect: Geometry mapping from main thread, or ``None`` if unavailable.

        """
        fut = self._rect_queries.pop(req_id, None)
        if fut is None or fut.done():
            return
        data = rect if rect is not None else {}
        result: BoundingClientRect = {
            "x": float(data.get("x", 0.0)),
            "y": float(data.get("y", 0.0)),
            "width": float(data.get("width", 0.0)),
            "height": float(data.get("height", 0.0)),
            "top": float(data.get("top", 0.0)),
            "right": float(data.get("right", 0.0)),
            "bottom": float(data.get("bottom", 0.0)),
            "left": float(data.get("left", 0.0)),
        }
        fut.set_result(result)

    def dispose(self) -> None:
        """Cancel any pending flush timer and clear port listener state."""
        self._disposed = True
        if self._flush_handle is not None:
            self._flush_handle.cancel()
            self._flush_handle = None
        for fut in list(self._rect_queries.values()):
            if not fut.done():
                fut.cancel()
        self._rect_queries.clear()
        self._pending_ops.clear()
        self._listeners_by_hid.clear()
        self._observers_by_node.clear()
