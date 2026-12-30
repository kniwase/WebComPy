"""Fake port implementations for browserless testing."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import logging
import re
from collections import deque
from collections.abc import Callable, Coroutine, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast
from unittest.mock import MagicMock

from webcompy.files._local_file import LocalFile
from webcompy.ports._async_scheduler import AsyncSchedulerPort
from webcompy.ports._blob_url import BlobUrlPort
from webcompy.ports._clipboard import ClipboardPort
from webcompy.ports._custom_element import CustomElementBinding, CustomElementPort
from webcompy.ports._dom import BoundingClientRect, DOMEvent, DOMNode
from webcompy.ports._download import DownloadPort
from webcompy.ports._event_source import EventSourcePort
from webcompy.ports._fetch import ByteFetchStream, FetchPort, FetchStream, Response
from webcompy.ports._ffi import FFIPort
from webcompy.ports._file import FilePort
from webcompy.ports._history import HistoryPort
from webcompy.ports._host import HostPort
from webcompy.ports._indexed_db import BufferLike, IndexedDBPort, StorageQuotaError
from webcompy.ports._media_query import MediaQueryPort
from webcompy.ports._storage import StorageArea, StoragePort
from webcompy.ports._transition import TransitionPort, TransitionStyle
from webcompy.ports._websocket import WebSocketConnection, WebSocketPort
from webcompy_server.ports._dom import ServerDOMPort
from webcompy_server.ports._virtual_dom import VirtualDOMEvent
from webcompy_testing._dom import FakeDOMNode

_logger = logging.getLogger(__name__)

_MAX_DRAIN_ITERATIONS = 1000


class _FakeCustomElementBinding(CustomElementBinding):
    def __init__(self, port: FakeCustomElementPort) -> None:
        self._port = port

    def dispose(self) -> None:
        self._port.disposed_bindings += 1


class FakeCustomElementPort(CustomElementPort):
    """Record custom-element registrations and bindings for assertions.

    Attributes:
        ensure_defined_calls: Recorded ``(name, observed_attributes,
            definition_key)`` definition requests.
        bind_calls: Recorded ``(node, observed_attributes)`` binding
            requests.
        disposed_bindings: Number of bindings disposed so far.
        connected: Connection state returned by
            ``is_document_connected``.

    """

    def __init__(self) -> None:
        self.ensure_defined_calls: list[tuple[str, tuple[str, ...], str]] = []
        self.bind_calls: list[tuple[Any, tuple[str, ...]]] = []
        self.disposed_bindings: int = 0
        self.connected: bool = False

    def ensure_defined(
        self,
        name: str,
        observed_attributes: tuple[str, ...],
        definition_key: str,
    ) -> None:
        """Record a custom-element definition request.

        Args:
            name: Custom element tag name.
            observed_attributes: Attributes observed by the element.
            definition_key: Deduplication key for the definition.

        """
        self.ensure_defined_calls.append((name, observed_attributes, definition_key))

    def bind(
        self,
        node: Any,
        *,
        observed_attributes: tuple[str, ...],
        on_connected: Any = None,
        on_disconnected: Any = None,
        on_attribute_changed: Any = None,
    ) -> CustomElementBinding:
        """Record a binding and return a disposable handle.

        Args:
            node: DOM node to bind.
            observed_attributes: Attributes observed by the binding.
            on_connected: Callback invoked when connected.
            on_disconnected: Callback invoked when disconnected.
            on_attribute_changed: Callback invoked on attribute changes.

        Returns:
            A binding handle whose ``dispose`` increments the counter.

        """
        self.bind_calls.append((node, observed_attributes))
        return _FakeCustomElementBinding(self)

    def is_document_connected(self, node: Any) -> bool:
        """Report whether a node is considered document-connected.

        Args:
            node: Node to check.

        Returns:
            ``True`` if the fake is configured as connected or the node reports
            ``isConnected``.

        """
        return self.connected or bool(getattr(node, "isConnected", False))


class FakeMediaQueryPort(MediaQueryPort):
    """Provide controllable media-query values for tests.

    Args:
        prefers_dark: Initial value for ``prefers_dark``.
        prefers_reduced_motion: Initial value for ``prefers_reduced_motion``.

    """

    def __init__(
        self,
        *,
        prefers_dark: bool = False,
        prefers_reduced_motion: bool = False,
    ) -> None:
        self._prefers_dark = prefers_dark
        self._prefers_reduced_motion = prefers_reduced_motion
        self._queries: dict[str, bool] = {}
        self._subscribers: dict[str, list[Callable[[bool], None]]] = {}

    def prefers_dark(self) -> bool:
        """Return the configured dark-mode preference.

        Returns:
            ``True`` if dark mode is preferred.

        """
        return self._prefers_dark

    def prefers_reduced_motion(self) -> bool:
        """Return the configured reduced-motion preference.

        Returns:
            ``True`` if reduced motion is preferred.

        """
        return self._prefers_reduced_motion

    def set_prefers_reduced_motion(self, value: bool) -> None:
        """Update the reduced-motion preference.

        Args:
            value: New preference value.

        """
        self._prefers_reduced_motion = value

    def matches(self, query: str) -> bool:
        """Return whether a media query currently matches.

        Args:
            query: Media query string to evaluate.

        Returns:
            The configured match state for the query, or ``False`` when
            the query has not been configured.

        """
        return self._queries.get(query, False)

    def subscribe(self, query: str, callback: Callable[[bool], None]) -> Callable[[], None]:
        """Subscribe to changes of a media query.

        Args:
            query: Media query string to observe.
            callback: Callable invoked with the new match state on change.

        Returns:
            An idempotent callable that removes the subscription.

        """
        subscribers = self._subscribers.setdefault(query, [])
        subscribers.append(callback)
        removed = False

        def _unsubscribe() -> None:
            nonlocal removed
            if removed:
                return
            removed = True
            with contextlib.suppress(ValueError):
                subscribers.remove(callback)

        return _unsubscribe

    def set_query(self, query: str, matches: bool) -> None:
        """Set the match state for a media query and notify subscribers.

        Args:
            query: Media query string to update.
            matches: New match state for the query.

        """
        self._queries[query] = bool(matches)
        for callback in list(self._subscribers.get(query, ())):
            callback(bool(matches))


class FakeBrowserDOMPort(ServerDOMPort):
    """Provide an in-memory DOM with synthetic document listeners.

    Attributes:
        body: Document body node.

    """

    def __init__(self) -> None:
        super().__init__()
        self._html = FakeDOMNode("html")
        self._html.__webcompy_document_root__ = True
        self._head = FakeDOMNode("head")
        self._body = FakeDOMNode("body")
        self._html.appendChild(self._head)
        self._html.appendChild(self._body)
        self._document_listeners: dict[str, list[Any]] = {}
        self._bounding_rects: dict[int, BoundingClientRect] = {}

    @property
    def body(self) -> FakeDOMNode:
        """Return the document body node."""
        return self._body

    def create_element(self, tag: str) -> FakeDOMNode:
        """Create an element node.

        Args:
            tag: Tag name for the new element.

        Returns:
            A new ``FakeDOMNode`` with the given tag.

        """
        return FakeDOMNode(tag)

    def create_element_ns(self, namespace: str, tag: str) -> FakeDOMNode:
        """Create an element node in the given namespace.

        Args:
            namespace: Namespace URI for the new element.
            tag: Tag name for the new element.

        Returns:
            A new ``FakeDOMNode`` with the given tag and namespace.

        """
        return FakeDOMNode(tag, namespace_uri=namespace)

    def create_text_node(self, text: str) -> FakeDOMNode:
        """Create a text node.

        Args:
            text: Text content for the node.

        Returns:
            A new text ``FakeDOMNode``.

        """
        return FakeDOMNode("#text", text_content=text)

    def create_comment(self, data: str) -> FakeDOMNode:
        """Create a comment node.

        Args:
            data: Comment text.

        Returns:
            A new comment ``FakeDOMNode``.

        """
        return FakeDOMNode("#comment", text_content=data)

    def query_selector(self, selector: str) -> FakeDOMNode | None:
        """Find the first node matching a simple selector.

        Args:
            selector: CSS selector supporting tag, ``#id``, or
                ``tag[attr="value"]``.

        Returns:
            The first matching node or ``None`` when no match exists.

        """
        if ">" in selector:
            return None
        tag_match = re.match(r"([a-zA-Z][a-zA-Z0-9]*)", selector)
        id_match = re.match(r"#([a-zA-Z][a-zA-Z0-9_-]*)", selector)
        attr_match = re.match(r'([a-zA-Z][a-zA-Z0-9]*)\[([a-zA-Z_-]+)="([^"]*)"\]', selector)
        presence_match = re.match(r"([a-zA-Z][a-zA-Z0-9]*)\[([a-zA-Z_-]+)\]$", selector)

        if id_match:
            return _find_by_id(self._html, id_match.group(1))
        if attr_match:
            return _find_by_tag_attr(self._html, attr_match.group(1), attr_match.group(2), attr_match.group(3))
        if presence_match:
            return _find_by_tag_attr_present(self._html, presence_match.group(1), presence_match.group(2))
        if tag_match:
            return _find_by_tag(self._html, tag_match.group(1))
        return None

    def query_selector_all(
        self,
        selector: str,
        *,
        root: Any | None = None,
    ) -> list[DOMNode]:
        """Find all nodes matching ``selector`` within ``root`` or document.

        Args:
            selector: CSS selector string. Comma-separated groups and
                ``:not()`` are supported for the overlay use case.
            root: Optional subtree root.

        Returns:
            Matching nodes in document order.

        """
        scope = root if root is not None else self._html
        if not isinstance(scope, FakeDOMNode):
            return []
        collected: list[FakeDOMNode] = []
        stack: list[FakeDOMNode] = [scope]
        while stack:
            node = stack.pop()
            if node.nodeType == 1 and _node_matches_fake_selector(node, selector):
                collected.append(node)
            children = node.childNodes
            for index in range(children.length - 1, -1, -1):
                child = children[index]
                if isinstance(child, FakeDOMNode):
                    stack.append(child)
        order: list[FakeDOMNode] = []
        s: list[FakeDOMNode] = [scope]
        while s:
            cur = s.pop()
            order.append(cur)
            kids = cur.childNodes
            for idx in range(kids.length - 1, -1, -1):
                ch = kids[idx]
                if isinstance(ch, FakeDOMNode):
                    s.append(ch)
        index_map = {id(n): i for i, n in enumerate(order)}
        collected.sort(key=lambda n: index_map.get(id(n), len(order)))
        return cast("list[DOMNode]", collected)

    def get_element_by_id(self, element_id: str) -> FakeDOMNode | None:
        """Return the element with the given identifier.

        Args:
            element_id: Value of the ``id`` attribute to search for.

        Returns:
            The matching node or ``None``.

        """
        return _find_by_id(self._html, element_id)

    def add_document_event_listener(
        self, event_type: str, handler: Any, *, capture: bool = False
    ) -> Callable[[], None]:
        """Register a document-level event listener.

        Args:
            event_type: Event type to listen for.
            handler: Callback invoked when the event is dispatched.
            capture: Accepted for interface parity; the fake dispatches
                to registered handlers regardless of event phase.

        Returns:
            A callable that removes the listener.

        """
        self._document_listeners.setdefault(event_type, []).append(handler)

        def _remove() -> None:
            listeners = self._document_listeners.get(event_type)
            if listeners is None:
                return
            with contextlib.suppress(ValueError):
                listeners.remove(handler)

        return _remove

    def dispatch_document_event(self, event_type: str, event: Any = None) -> None:
        """Dispatch a synthetic document event.

        Args:
            event_type: Event type to dispatch.
            event: Payload forwarded to registered handlers.

        """
        for handler in list(self._document_listeners.get(event_type, ())):
            if handler in self._document_listeners.get(event_type, ()):
                handler(event)

    def set_bounding_client_rect(self, node: DOMNode, rect: BoundingClientRect) -> None:
        """Configure a synthetic bounding rectangle for ``node`` in tests.

        Args:
            node: Target DOM node.
            rect: Bounding rectangle coordinates returned by queries.

        """
        self._bounding_rects[id(node)] = rect

    async def query_bounding_client_rect(self, node: DOMNode) -> BoundingClientRect:
        """Return configured or zeroed bounding rectangle metrics for ``node``.

        Args:
            node: Target DOM node.

        Returns:
            Registered :class:`BoundingClientRect` or zeroed rectangle defaults.

        """
        rect = self._bounding_rects.get(id(node))
        if rect is not None:
            return cast("BoundingClientRect", dict(rect))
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


def _find_by_tag(node: FakeDOMNode, tag: str) -> FakeDOMNode | None:
    if node.nodeName.lower() == tag.lower():
        return node
    for i in range(node.childNodes.length):
        child = node.childNodes[i]
        if isinstance(child, FakeDOMNode):
            result = _find_by_tag(child, tag)
            if result is not None:
                return result
    return None


def _find_by_id(node: FakeDOMNode, element_id: str) -> FakeDOMNode | None:
    if node.getAttribute("id") == element_id:
        return node
    for i in range(node.childNodes.length):
        child = node.childNodes[i]
        if isinstance(child, FakeDOMNode):
            result = _find_by_id(child, element_id)
            if result is not None:
                return result
    return None


def _find_by_tag_attr_present(node: FakeDOMNode, tag: str, attr_name: str) -> FakeDOMNode | None:
    if node.nodeType == 1 and node.nodeName.lower() == tag.lower() and node.getAttribute(attr_name) is not None:
        return node
    children = getattr(node, "childNodes", ())
    for i in range(len(children)):
        child = children[i]
        if isinstance(child, FakeDOMNode):
            found = _find_by_tag_attr_present(child, tag, attr_name)
            if found is not None:
                return found
    return None


def _find_by_tag_attr(node: FakeDOMNode, tag: str, attr_name: str, attr_value: str) -> FakeDOMNode | None:
    if node.nodeName.lower() == tag.lower() and node.getAttribute(attr_name) == attr_value:
        return node
    for i in range(node.childNodes.length):
        child = node.childNodes[i]
        if isinstance(child, FakeDOMNode):
            result = _find_by_tag_attr(child, tag, attr_name, attr_value)
            if result is not None:
                return result
    return None


def _node_matches_fake_selector(node: FakeDOMNode, selector: str) -> bool:
    for group in selector.split(","):
        group = group.strip()
        if group and _fake_group_matches(node, group):
            return True
    return False


def _fake_group_matches(node: FakeDOMNode, group: str) -> bool:
    if ":not(" in group:
        outer, _, inner = group.partition(":not(")
        inner = inner.rstrip(")")
        outer = outer.strip()
        if not _fake_simple_attr_match(node, outer):
            return False
        return not _fake_simple_attr_match(node, inner.strip())
    return _fake_simple_attr_match(node, group)


def _fake_simple_attr_match(node: FakeDOMNode, expr: str) -> bool:
    expr = expr.strip()
    if not expr:
        return False
    if expr == "*":
        return True
    tag: str | None = None
    tag_m = re.match(r"^([a-zA-Z][a-zA-Z0-9]*)", expr)
    rest = expr
    if tag_m:
        tag = tag_m.group(1).lower()
        rest = expr[len(tag_m.group(1)) :]
        if not rest.strip():
            return node.nodeName.lower() == tag
    rest = rest.strip()
    if tag is not None and not rest:
        return node.nodeName.lower() == tag
    attr_re = re.compile(r'^\[([a-zA-Z0-9_-]+)(?:="([^"]*)")?\]')
    has_predicate = False
    while rest:
        rest = rest.strip()
        if not rest:
            break
        m = attr_re.match(rest)
        if m is None:
            return False
        has_predicate = True
        attr_name = m.group(1)
        attr_value = m.group(2)
        actual = node.getAttribute(attr_name)
        if attr_value is None:
            if actual is None:
                return False
        else:
            if actual != attr_value:
                return False
        rest = rest[m.end() :]
    if has_predicate:
        return not (tag is not None and node.nodeName.lower() != tag)
    if tag is not None:
        return node.nodeName.lower() == tag
    return False


class FakeBrowserHostPort(HostPort):
    """Provide synthetic window events and macro-task scheduling."""

    def __init__(self, dom_port: FakeBrowserDOMPort | None = None) -> None:
        self._window_listeners: dict[str, list[Any]] = {}
        self._dom_port = dom_port
        self.downloads: list[tuple[bytes, str, str]] = []

    def schedule_macro_task(self, callback: Any) -> None:
        """Execute a macro task immediately.

        Args:
            callback: Callable to invoke synchronously.

        """
        callback()

    def add_window_event_listener(self, event_type: str, handler: Any) -> Callable[[], None]:
        """Register a window-level event listener.

        Args:
            event_type: Event type to listen for.
            handler: Callback invoked when the event is dispatched.

        Returns:
            A callable that removes the listener.

        """
        self._window_listeners.setdefault(event_type, []).append(handler)

        def _remove() -> None:
            listeners = self._window_listeners.get(event_type)
            if listeners is None:
                return
            with contextlib.suppress(ValueError):
                listeners.remove(handler)

        return _remove

    def dispatch_window_event(self, event_type: str, event: Any = None) -> None:
        """Dispatch a synthetic window event.

        Args:
            event_type: Event type to dispatch.
            event: Payload forwarded to registered handlers.

        """
        for handler in list(self._window_listeners.get(event_type, ())):
            if handler in self._window_listeners.get(event_type, ()):
                handler(event)

    def create_js_global_getter(
        self,
        name: str,
        *,
        wrapper: Any = None,
        default: Any = None,
    ) -> Any:
        """Create a getter for a synthetic JavaScript global.

        Args:
            name: Global name.
            wrapper: Optional wrapper applied to the retrieved value.
            default: Value returned when no wrapper is provided.

        Returns:
            A zero-argument getter returning the wrapped or default value.

        """

        def _getter() -> Any:
            if self._dom_port is not None and name == "document":
                doc = self._dom_port._html  # type: ignore[attr-defined]
                fake_active = getattr(doc, "_fake_active_element", None)
                if wrapper is not None:
                    if fake_active is not None:
                        fake_doc = type("FakeDoc", (), {"activeElement": fake_active})()
                        return wrapper(fake_doc)
                    return wrapper(None)
            if wrapper is not None:
                return wrapper(None)
            return default

        return _getter

    def trigger_download(
        self,
        data: bytes | memoryview,
        filename: str,
        mime_type: str = "application/octet-stream",
    ) -> None:
        """Record a synthetic browser download for test assertions.

        Args:
            data: Raw binary file payload.
            filename: Suggested download filename.
            mime_type: MIME type for the download.

        """
        self.downloads.append((bytes(data), filename, mime_type))


class FakeBrowserFFIPort(FFIPort):
    """Provide ``FFIPort`` behavior without a JavaScript bridge."""

    def create_proxy(self, obj: Any) -> Any:
        """Create a mock proxy that forwards calls to ``obj``.

        Args:
            obj: Callable to wrap.

        Returns:
            A ``MagicMock`` proxy with a ``destroy`` method.

        """
        proxy = MagicMock(side_effect=obj)
        proxy.destroy = MagicMock()
        return proxy

    def destroy_proxy(self, proxy: Any) -> None:
        """Destroy a proxy created by ``create_proxy``.

        Args:
            proxy: Proxy to destroy.

        """
        if hasattr(proxy, "destroy"):
            proxy.destroy()

    def is_none(self, obj: Any) -> bool:
        """Check whether a value is ``None``.

        Args:
            obj: Value to test.

        Returns:
            ``True`` when ``obj`` is ``None``.

        """
        return obj is None

    def to_js(self, obj: Any, **kwargs: Any) -> Any:
        """Return the value unchanged as a JS equivalent.

        Args:
            obj: Value to convert.
            **kwargs: Additional conversion options.

        Returns:
            ``obj`` unchanged.

        """
        return obj

    def assign(self, target: Any, source: Any) -> None:
        """Merge ``source`` into ``target``.

        Args:
            target: Mapping to update.
            source: Mapping whose entries are copied into ``target``.

        """
        target.update(source)


class _FakeFetchStream(FetchStream):
    def __init__(
        self,
        chunks: list[str],
        status_code: int,
        headers: dict[str, str],
        ok: bool,
        port: FakeFetchPort,
        key: tuple[str, str],
    ) -> None:
        super().__init__(status_code, headers, ok)
        self._chunks = iter(chunks)
        self._port = port
        self._key = key
        self.aborted = False

    async def __anext__(self) -> str:
        if self._closed:
            raise StopAsyncIteration
        try:
            return next(self._chunks)
        except StopIteration:
            raise StopAsyncIteration from None

    def close(self) -> None:
        if self._closed:
            return
        super().close()
        self.aborted = True
        self._port.aborted_streams.append(self._key)


class _FakeByteFetchStream(ByteFetchStream):
    def __init__(
        self,
        chunks: list[bytes],
        status_code: int,
        headers: dict[str, str],
        ok: bool,
        port: FakeFetchPort,
        key: tuple[str, str],
    ) -> None:
        super().__init__(status_code, headers, ok)
        self._chunks = iter(chunks)
        self._port = port
        self._key = key
        self.aborted = False

    async def __anext__(self) -> bytes:
        if self._closed:
            raise StopAsyncIteration
        try:
            return next(self._chunks)
        except StopIteration:
            raise StopAsyncIteration from None

    def close(self) -> None:
        if self._closed:
            return
        super().close()
        self.aborted = True
        self._port.aborted_streams.append(self._key)


@dataclass
class RecordedRequest:
    """A fetch request observed by a fake fetch port.

    Attributes:
        method: HTTP method of the observed request.
        url: Target URL of the observed request.
        headers: Request headers mapping.
        body: Request body (text or bytes), or ``None``.

    """

    method: str
    url: str
    headers: dict[str, str]
    body: str | bytes | None


class FakeFetchPort(FetchPort):
    """Serve canned fetch responses and streams for assertions.

    Args:
        responses: Mapping from ``(method, url)`` to canned ``Response``.
        streams: Mapping from ``(method, url)`` to scripted text chunk lists.
        byte_streams: Mapping from ``(method, url)`` to scripted binary chunk lists.

    Attributes:
        aborted_streams: Recorded ``(method, url)`` pairs of streams
            closed before completion.
        requests: Recorded requests in arrival order.

    """

    def __init__(
        self,
        responses: dict[tuple[str, str], Response] | None = None,
        streams: dict[tuple[str, str], list[str]] | None = None,
        byte_streams: dict[tuple[str, str], list[bytes]] | None = None,
    ) -> None:
        self._responses = responses or {}
        self._streams = streams or {}
        self._byte_streams = byte_streams or {}
        self.aborted_streams: list[tuple[str, str]] = []
        self.requests: list[RecordedRequest] = []

    async def fetch(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> Response:
        """Return a canned response for the requested URL.

        Args:
            url: Target URL.
            method: HTTP method.
            headers: Optional request headers.
            body: Optional request body as text or bytes.

        Returns:
            The canned ``Response`` for ``(method, url)``.

        Raises:
            KeyError: If no response is registered for the key.

        """
        self.requests.append(
            RecordedRequest(method=method, url=url, headers=dict(headers) if headers else {}, body=body)
        )
        key = (method, url)
        if key in self._responses:
            return self._responses[key]
        raise KeyError(
            f"No canned response registered for {method} {url}. Registered keys: {list(self._responses.keys())}"
        )

    async def stream(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> FetchStream:
        """Return a scripted stream for the requested URL.

        Args:
            url: Target URL.
            method: HTTP method.
            headers: Optional request headers.
            body: Optional request body as text or bytes.

        Returns:
            A ``FetchStream`` yielding the scripted chunks.

        Raises:
            KeyError: If no stream or response is registered for the key.

        """
        self.requests.append(
            RecordedRequest(method=method, url=url, headers=dict(headers) if headers else {}, body=body)
        )
        key = (method, url)
        response = self._responses.get(key)
        if key in self._streams:
            if response is not None:
                return _FakeFetchStream(
                    list(self._streams[key]), response.status_code, response.headers, response.ok, self, key
                )
            return _FakeFetchStream(
                list(self._streams[key]), 200, {"content-type": "text/event-stream"}, True, self, key
            )
        if response is not None:
            return _FakeFetchStream([response.text], response.status_code, response.headers, response.ok, self, key)
        raise KeyError(
            f"No scripted stream or canned response registered for {method} {url}. "
            f"Registered stream keys: {list(self._streams.keys())}; response keys: {list(self._responses.keys())}"
        )

    async def stream_bytes(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> ByteFetchStream:
        """Return a scripted binary stream for the requested URL.

        Args:
            url: Target URL.
            method: HTTP method.
            headers: Optional request headers.
            body: Optional request body as text or bytes.

        Returns:
            A ``ByteFetchStream`` yielding the scripted binary chunks.

        Raises:
            KeyError: If no binary stream or response is registered for the key.

        """
        self.requests.append(
            RecordedRequest(method=method, url=url, headers=dict(headers) if headers else {}, body=body)
        )
        key = (method, url)
        response = self._responses.get(key)
        if key in self._byte_streams:
            if response is not None:
                return _FakeByteFetchStream(
                    list(self._byte_streams[key]), response.status_code, response.headers, response.ok, self, key
                )
            return _FakeByteFetchStream(
                list(self._byte_streams[key]),
                200,
                {"content-type": "application/vnd.webcompy.rpc-stream+bin"},
                True,
                self,
                key,
            )
        if response is not None:
            payload = response.content if response.content else response.text.encode("utf-8")
            chunks = [payload] if payload else []
            return _FakeByteFetchStream(chunks, response.status_code, response.headers, response.ok, self, key)
        raise KeyError(
            f"No scripted binary stream or canned response registered for {method} {url}. "
            f"Registered byte stream keys: {list(self._byte_streams.keys())}; "
            f"response keys: {list(self._responses.keys())}"
        )


class FakeHistoryPort(HistoryPort):
    """Record history navigation calls for assertions.

    Args:
        mode: Router mode to simulate.
        initial_path: Initial path for the history.

    Attributes:
        pushed_urls: Recorded ``(path, state)`` pairs passed to
            ``push_url``.
        replaced_urls: Recorded ``(path, state)`` pairs passed to
            ``replace_url``.

    """

    def __init__(self, *, mode: Literal["hash", "history"] = "history", initial_path: str = "/") -> None:
        super().__init__(initial_path, mode=mode)
        self.pushed_urls: list[tuple[str, dict[str, Any] | None]] = []
        self.replaced_urls: list[tuple[str, dict[str, Any] | None]] = []

    def push_url(self, path: str, state: dict[str, Any] | None = None) -> None:
        """Record a push navigation.

        Args:
            path: Path to push.
            state: Optional navigation state.

        """
        self.pushed_urls.append((path, state))

    def replace_url(self, path: str, state: dict[str, Any] | None = None) -> None:
        """Record a replace navigation.

        Args:
            path: Path to replace the current entry with.
            state: Optional navigation state.

        """
        self.replaced_urls.append((path, state))

    def current_search(self) -> str:
        """Return the current search string.

        Returns:
            An empty search string in the fake implementation.

        """
        return ""

    def history_state(self) -> object | None:
        """Return the current history state.

        Returns:
            The stored navigation state.

        """
        return self._state

    def refresh_from_window(self) -> None:
        """Synchronize the fake history with the window location."""
        pass


class _PendingTask:
    """Bookkeeping stand-in for a scheduled coroutine.

    The fake never runs a scheduled coroutine itself; it only records it for a
    later explicit ``drain()``. The returned stand-in satisfies the small
    ``asyncio.Task`` surface that dynamic-element hydration uses (``done``,
    ``cancel``, ``cancelled``, ``exception``, ``add_done_callback``) without
    requiring an event loop at ``schedule()`` time, so sync test contexts do not
    leak un-awaited placeholder coroutines. ``drain()``/``await_pending()``
    settle the stand-ins of the coroutines they execute: the stand-in is marked
    done, the executed coroutine's exception (if any) is recorded, and registered
    done callbacks are invoked. Cancelling an un-executed stand-in drops the
    recorded coroutine so a later ``drain()`` does not run it (mirroring real
    task cancellation in the browser scheduler); cancelling an executed
    stand-in returns ``False`` and is a no-op.
    """

    def __init__(self, scheduler: FakeAsyncSchedulerPort, coro: Coroutine[Any, Any, Any]) -> None:
        self._scheduler = scheduler
        self._coro = coro
        self._done = False
        self._cancelled = False
        self._exception: BaseException | None = None
        self._callbacks: list[Any] = []

    def _settle(self, exception: BaseException | None) -> None:
        if self._done:
            return
        self._done = True
        self._exception = exception
        callbacks = self._callbacks
        self._callbacks = []
        for callback in callbacks:
            callback(self)

    def add_done_callback(self, callback: Any) -> None:
        self._callbacks.append(callback)

    def remove_done_callback(self, callback: Any) -> None:
        with contextlib.suppress(ValueError):
            self._callbacks.remove(callback)

    def cancel(self) -> bool:
        if self._done:
            return False
        self._cancelled = True
        self._done = True
        with contextlib.suppress(ValueError):
            self._scheduler._coroutines.remove(self._coro)
        with contextlib.suppress(ValueError):
            self._scheduler._render_coroutines.remove(self._coro)
        return True

    def cancelled(self) -> bool:
        return self._cancelled

    def done(self) -> bool:
        return self._done

    def exception(self) -> BaseException | None:
        return self._exception


class FakeAsyncSchedulerPort(AsyncSchedulerPort):
    """Queue coroutines and expose a drainable pending-task surface."""

    def __init__(self) -> None:
        self._coroutines: list[Coroutine[Any, Any, Any]] = []
        self._render_coroutines: list[Coroutine[Any, Any, Any]] = []
        self._tasks: list[_PendingTask] = []

    def schedule(
        self,
        coro: Coroutine[Any, Any, Any],
        *,
        render: bool = False,
    ) -> asyncio.Task[Any]:
        """Schedule a coroutine without running it.

        Args:
            coro: Coroutine to queue.
            render: Whether the coroutine is part of the render phase.

        Returns:
            A pending-task stand-in resembling ``asyncio.Task``.

        """
        self._coroutines.append(coro)
        if render:
            self._render_coroutines.append(coro)
        task = _PendingTask(self, coro)
        self._tasks.append(task)
        return cast("asyncio.Task[Any]", task)

    async def _execute(self, coros: list[Coroutine[Any, Any, Any]]) -> None:
        results = await asyncio.gather(*coros, return_exceptions=True)
        for coro, result in zip(coros, results, strict=True):
            for task in self._tasks:
                if task._coro is coro:
                    task._settle(result if isinstance(result, BaseException) else None)
                    break

    async def drain(self) -> None:
        """Execute all queued coroutines, including those scheduled recursively."""
        iteration = 0
        while self._coroutines:
            coros = list(self._coroutines)
            self._coroutines = []
            self._render_coroutines = [c for c in self._render_coroutines if c not in coros]
            await self._execute(coros)
            iteration += 1
            if iteration > _MAX_DRAIN_ITERATIONS:
                _logger.warning(
                    "FakeAsyncSchedulerPort.drain exceeded %d drain iterations; "
                    "possible recursive scheduling bug (%d coroutines still collected)",
                    _MAX_DRAIN_ITERATIONS,
                    len(self._coroutines),
                )
                break

    async def await_pending(self, *, only_render: bool = False) -> None:
        """Await pending coroutines.

        Args:
            only_render: When ``True``, await only render-phase coroutines;
                otherwise drain all.

        """
        if not only_render:
            await self.drain()
            return
        iteration = 0
        while self._render_coroutines:
            coros = list(self._render_coroutines)
            self._render_coroutines = []
            self._coroutines = [c for c in self._coroutines if c not in coros]
            await self._execute(coros)
            iteration += 1
            if iteration > _MAX_DRAIN_ITERATIONS:
                _logger.warning(
                    "FakeAsyncSchedulerPort.await_pending exceeded %d drain iterations; "
                    "possible recursive scheduling bug (%d render coroutines still collected)",
                    _MAX_DRAIN_ITERATIONS,
                    len(self._render_coroutines),
                )
                break


class FakeTransitionStyle:
    def __init__(self, values: dict[str, str] | None = None) -> None:
        self._values = dict(values or {})

    def get_property_value(self, name: str) -> str:
        return self._values.get(name, "")


class FakeTransitionPort(TransitionPort):
    """Transition port driven by a logical frame queue and virtual clock.

    ``flush_frame()`` executes the callbacks scheduled for the next frame and
    ``advance_time(ms)`` moves the virtual clock forward, firing due
    timeouts. Per-node computed styles are registered via ``set_style``.

    Attributes:
        enabled: Whether transition callbacks run; toggled with
            ``set_enabled``.

    """

    def __init__(self) -> None:
        self._enabled = True
        self._frame_callbacks: list[Callable[[], Any]] = []
        self._timeouts: list[tuple[float, int, Callable[[], Any]]] = []
        self._timeout_seq = 0
        self._now = 0.0
        self._styles: dict[int, dict[str, str]] = {}

    @property
    def enabled(self) -> bool:
        """Return whether transitions are enabled."""
        return self._enabled

    def set_enabled(self, value: bool) -> None:
        """Enable or disable transition callbacks.

        Args:
            value: ``True`` to enable transitions.

        """
        self._enabled = value

    def schedule_next_frame(self, callback: Callable[[], Any]) -> Callable[[], None]:
        """Schedule a callback for the next frame.

        Args:
            callback: Callable invoked on the next flushed frame.

        Returns:
            A callable that cancels the scheduled frame callback.

        """
        self._frame_callbacks.append(callback)

        def _cancel() -> None:
            if callback in self._frame_callbacks:
                self._frame_callbacks.remove(callback)

        return _cancel

    def schedule_timeout(
        self,
        callback: Callable[[], Any],
        delay_ms: float,
    ) -> Callable[[], None]:
        """Schedule a callback after a delay on the virtual clock.

        Args:
            callback: Callable to invoke when the timeout fires.
            delay_ms: Delay in milliseconds.

        Returns:
            A callable that cancels the scheduled timeout.

        """
        self._timeout_seq += 1
        seq = self._timeout_seq
        self._timeouts.append((self._now + delay_ms, seq, callback))

        def _cancel() -> None:
            self._timeouts = [entry for entry in self._timeouts if entry[1] != seq]

        return _cancel

    def flush_frame(self) -> None:
        """Execute callbacks scheduled for the next frame."""
        callbacks = list(self._frame_callbacks)
        self._frame_callbacks.clear()
        for callback in callbacks:
            callback()

    def advance_time(self, ms: float) -> None:
        """Advance the virtual clock and fire due timeouts.

        Args:
            ms: Milliseconds to advance.

        """
        self._now += ms
        due = [entry for entry in self._timeouts if entry[0] <= self._now]
        self._timeouts = [entry for entry in self._timeouts if entry[0] > self._now]
        for _, _, callback in due:
            callback()

    def flush_all(self) -> None:
        """Flush one frame and advance the clock to fire all timeouts."""
        self.flush_frame()
        self.advance_time(10**9)

    def get_computed_style(self, node: DOMNode) -> TransitionStyle:
        """Return the fake computed style for a node.

        Args:
            node: Node whose style is requested.

        Returns:
            A ``TransitionStyle`` reflecting values set via ``set_style``.

        """
        return FakeTransitionStyle(self._styles.get(id(node), {}))

    def set_style(self, node: DOMNode, name: str, value: str) -> None:
        """Set a CSS property in the fake computed-style table.

        Args:
            node: Node to associate the style with.
            name: CSS property name.
            value: CSS property value.

        """
        self._styles.setdefault(id(node), {})[name] = value


class _FakeEventSourceRegistration:
    __slots__ = ("events", "on_close", "on_error", "on_message", "on_open", "url")

    def __init__(
        self,
        url: str,
        events: tuple[str, ...],
        on_open: Any,
        on_message: Any,
        on_error: Any,
        on_close: Any,
    ) -> None:
        self.url = url
        self.events = events
        self.on_open = on_open
        self.on_message = on_message
        self.on_error = on_error
        self.on_close = on_close


class FakeEventSourcePort(EventSourcePort):
    """Track server-sent-event subscriptions and allow synthetic events.

    Attributes:
        open_calls: Recorded ``(url, events)`` subscription requests.
        open_connections: Currently active ``(url, events)``
            subscriptions.

    """

    def __init__(self) -> None:
        self._registrations: list[_FakeEventSourceRegistration] = []
        self.open_calls: list[tuple[str, tuple[str, ...]]] = []

    def open(
        self,
        url: str,
        *,
        events: tuple[str, ...],
        on_open: Any = None,
        on_message: Any = None,
        on_error: Any = None,
        on_close: Any = None,
    ) -> Callable[[], None]:
        """Register a synthetic event-source subscription.

        Args:
            url: Event source URL.
            events: Event types to subscribe to.
            on_open: Callback invoked when the connection opens.
            on_message: Callback invoked for incoming messages.
            on_error: Callback invoked on connection error.
            on_close: Callback invoked when the connection closes.

        Returns:
            A callable that unregisters the subscription.

        """
        reg = _FakeEventSourceRegistration(url, tuple(events), on_open, on_message, on_error, on_close)
        self._registrations.append(reg)
        self.open_calls.append((url, tuple(events)))

        def _cleanup() -> None:
            with contextlib.suppress(ValueError):
                self._registrations.remove(reg)

        return _cleanup

    @property
    def open_connections(self) -> list[tuple[str, tuple[str, ...]]]:
        """Return active event-source subscriptions."""
        return [(reg.url, reg.events) for reg in self._registrations]

    def emit_event(self, url: str, event_type: str, data: str, last_event_id: str = "") -> None:
        """Emit a message event to matching subscriptions.

        Args:
            url: Event source URL.
            event_type: Event type.
            data: Event payload.
            last_event_id: Last event identifier.

        """
        for reg in list(self._registrations):
            if reg.url == url and event_type in reg.events:
                reg.on_message(event_type, data, last_event_id)

    def emit_open(self, url: str) -> None:
        """Trigger ``on_open`` for subscriptions to ``url``.

        Args:
            url: Event source URL.

        """
        for reg in list(self._registrations):
            if reg.url == url:
                reg.on_open()

    def emit_error(self, url: str) -> None:
        """Trigger ``on_error`` for subscriptions to ``url``.

        Args:
            url: Event source URL.

        """
        for reg in list(self._registrations):
            if reg.url == url:
                reg.on_error()

    def emit_close(self, url: str) -> None:
        """Trigger ``on_close`` for subscriptions to ``url``.

        Args:
            url: Event source URL.

        """
        for reg in list(self._registrations):
            if reg.url == url:
                reg.on_close()


class _FakeWebSocketRegistration:
    __slots__ = (
        "on_binary",
        "on_close",
        "on_error",
        "on_message",
        "on_open",
        "protocols",
        "sent",
        "url",
    )

    def __init__(
        self,
        url: str,
        protocols: tuple[str, ...],
        on_open: Any,
        on_message: Any,
        on_binary: Any,
        on_error: Any,
        on_close: Any,
    ) -> None:
        self.url = url
        self.protocols = protocols
        self.on_open = on_open
        self.on_message = on_message
        self.on_binary = on_binary
        self.on_error = on_error
        self.on_close = on_close
        self.sent: list[str | bytes] = []


def _fake_accepts_binary_arg(callback: Any) -> bool:
    try:
        sig = inspect.signature(callback)
    except (TypeError, ValueError):
        return True
    for param in sig.parameters.values():
        if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.POSITIONAL_ONLY):
            return True
        if param.kind == inspect.Parameter.POSITIONAL_OR_KEYWORD:
            return True
    return False


class FakeWebSocketConnection(WebSocketConnection):
    def __init__(self, port: FakeWebSocketPort, reg: _FakeWebSocketRegistration) -> None:
        self._port = port
        self._reg = reg
        self._closed = False

    def send(self, data: str | bytes) -> None:
        self._reg.sent.append(data)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        with contextlib.suppress(ValueError):
            self._port._registrations.remove(self._reg)


class FakeWebSocketPort(WebSocketPort):
    """Track WebSocket connections and allow synthetic message injection.

    Attributes:
        open_calls: Recorded ``(url, protocols)`` connection requests.
        open_connections: Currently active ``(url, protocols)``
            registrations.

    """

    def __init__(self) -> None:
        self._registrations: list[_FakeWebSocketRegistration] = []
        self.open_calls: list[tuple[str, tuple[str, ...]]] = []

    def open(
        self,
        url: str,
        *,
        protocols: tuple[str, ...] = (),
        on_open: Any = None,
        on_message: Any = None,
        on_binary: Any = None,
        on_error: Any = None,
        on_close: Any = None,
    ) -> WebSocketConnection:
        """Register a synthetic WebSocket connection.

        Args:
            url: WebSocket URL.
            protocols: Subprotocols requested for the connection.
            on_open: Callback invoked when the connection opens.
            on_message: Callback invoked for text messages.
            on_binary: Callback invoked for binary messages.
            on_error: Callback invoked on connection error.
            on_close: Callback invoked when the connection closes.

        Returns:
            A connection handle that records sent frames.

        """
        normalized = tuple(sorted(protocols))
        reg = _FakeWebSocketRegistration(url, normalized, on_open, on_message, on_binary, on_error, on_close)
        self._registrations.append(reg)
        self.open_calls.append((url, normalized))
        return FakeWebSocketConnection(self, reg)

    @property
    def open_connections(self) -> list[tuple[str, tuple[str, ...]]]:
        """Return active WebSocket registrations."""
        return [(reg.url, reg.protocols) for reg in self._registrations]

    def _matching(self, url: str, protocols: tuple[str, ...] | None) -> list[_FakeWebSocketRegistration]:
        if protocols is None:
            return [reg for reg in self._registrations if reg.url == url]
        normalized = tuple(sorted(protocols))
        return [reg for reg in self._registrations if reg.url == url and reg.protocols == normalized]

    def emit_open(self, url: str, protocols: tuple[str, ...] | None = None) -> None:
        """Trigger ``on_open`` for matching WebSocket registrations.

        Args:
            url: WebSocket URL.
            protocols: Protocols to match or ``None`` for any.

        """
        for reg in list(self._matching(url, protocols)):
            reg.on_open()

    def emit_message(self, url: str, text: str, protocols: tuple[str, ...] | None = None) -> None:
        """Deliver a text message to matching registrations.

        Args:
            url: WebSocket URL.
            text: Message payload.
            protocols: Protocols to match or ``None`` for any.

        """
        for reg in list(self._matching(url, protocols)):
            reg.on_message(text)

    def emit_binary(self, url: str, data: bytes = b"", protocols: tuple[str, ...] | None = None) -> None:
        """Deliver a binary message to matching registrations.

        Args:
            url: WebSocket URL.
            data: Binary payload bytes.
            protocols: Protocols to match or ``None`` for any.

        """
        raw_data: Any = data
        if isinstance(raw_data, tuple) and protocols is None:
            protocols = raw_data
            data = b""
        for reg in list(self._matching(url, protocols)):
            if reg.on_binary is not None:
                if _fake_accepts_binary_arg(reg.on_binary):
                    reg.on_binary(data)
                else:
                    reg.on_binary()

    def emit_error(self, url: str, protocols: tuple[str, ...] | None = None) -> None:
        """Trigger ``on_error`` for matching registrations.

        Args:
            url: WebSocket URL.
            protocols: Protocols to match or ``None`` for any.

        """
        for reg in list(self._matching(url, protocols)):
            reg.on_error()

    def emit_close(
        self,
        url: str,
        code: int = 1000,
        reason: str = "",
        was_clean: bool = True,
        protocols: tuple[str, ...] | None = None,
    ) -> None:
        """Close matching registrations and trigger ``on_close``.

        Args:
            url: WebSocket URL.
            code: Close status code.
            reason: Close reason.
            was_clean: Whether the close was clean.
            protocols: Protocols to match or ``None`` for any.

        """
        for reg in list(self._matching(url, protocols)):
            reg.on_close(code, reason, was_clean)
            with contextlib.suppress(ValueError):
                self._registrations.remove(reg)

    def sent_frames(self, url: str, protocols: tuple[str, ...] | None = None) -> list[str | bytes]:
        """Return payloads sent via matching WebSocket registrations.

        Args:
            url: WebSocket URL.
            protocols: Protocols to match or ``None`` for any.

        Returns:
            Concatenated list of sent text and binary frames.

        """
        frames: list[str | bytes] = []
        for reg in self._matching(url, protocols):
            frames.extend(reg.sent)
        return frames


class FakeStoragePort(StoragePort):
    """In-memory ``StoragePort`` for deterministic browserless unit tests.

    Args:
        local_initial: Optional initial entries for ``localStorage``.
        session_initial: Optional initial entries for ``sessionStorage``.
        fail_on_read: When ``True``, ``get_item`` simulates a storage policy block
            by returning ``None``.
        fail_on_write: When ``True``, ``set_item`` logs a warning matching
            quota/privacy mode failures without writing.
        fail_on_remove: When ``True``, ``remove_item`` logs a warning without
            removing.
        storage_unavailable: When ``True``, simulates restricted Web Storage
            (e.g., ``file://`` / ``null`` origin) where reads return ``None``
            and writes/subscriptions are non-fatal no-ops.

    Attributes:
        local: Mutable dictionary storing ``"local"`` area entries.
        session: Mutable dictionary storing ``"session"`` area entries.
        set_calls: Recorded ``(area, key, value)`` write attempts.
        remove_calls: Recorded ``(area, key)`` removal attempts.
        noop: Always ``False`` unless explicitly overridden for testing.
        storage_unavailable: Whether storage access is marked unavailable.

    """

    def __init__(
        self,
        local_initial: dict[str, str] | None = None,
        session_initial: dict[str, str] | None = None,
        *,
        fail_on_read: bool = False,
        fail_on_write: bool = False,
        fail_on_remove: bool = False,
        storage_unavailable: bool = False,
    ) -> None:
        self.noop: bool = False
        self.storage_unavailable: bool = storage_unavailable
        self.local: dict[str, str] = dict(local_initial or {})
        self.session: dict[str, str] = dict(session_initial or {})
        self.set_calls: list[tuple[StorageArea, str, str]] = []
        self.remove_calls: list[tuple[StorageArea, str]] = []
        self.fail_on_read = fail_on_read
        self.fail_on_write = fail_on_write
        self.fail_on_remove = fail_on_remove
        self._subscribers: dict[str, list[Callable[[str | None], None]]] = {}

    def _area_dict(self, area: StorageArea) -> dict[str, str]:
        return self.local if area == "local" else self.session

    def get_item(self, area: StorageArea, key: str) -> str | None:
        """Read a stored string value from the in-memory fake area.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.

        Returns:
            Stored string, or ``None`` when absent.

        """
        if self.storage_unavailable or self.fail_on_read:
            return None
        return self._area_dict(area).get(key)

    def set_item(self, area: StorageArea, key: str, value: str) -> None:
        """Write a string payload into the fake area unless configured to fail.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.
            value: String payload to persist.

        """
        if self.storage_unavailable:
            return
        if self.fail_on_write:
            _logger.warning("webcompy storage: failed to write key %r", key)
            return
        self.set_calls.append((area, key, value))
        self._area_dict(area)[key] = value

    def remove_item(self, area: StorageArea, key: str) -> None:
        """Remove a key from the fake area unless configured to fail.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.

        """
        if self.storage_unavailable:
            return
        if self.fail_on_remove:
            _logger.warning("webcompy storage: failed to remove key %r", key)
            return
        self.remove_calls.append((area, key))
        self._area_dict(area).pop(key, None)

    def subscribe_storage(
        self,
        key: str,
        callback: Callable[[str | None], None],
    ) -> Callable[[], None]:
        """Subscribe a callback to simulated cross-tab updates for ``key``.

        Args:
            key: Local storage key name to watch.
            callback: Handler invoked with incoming ``new_value`` or ``None``.

        Returns:
            Idempotent unsubscribe callable.

        """
        if self.storage_unavailable:
            return lambda: None
        self._subscribers.setdefault(key, []).append(callback)
        active = True

        def _unsubscribe() -> None:
            nonlocal active
            if not active:
                return
            active = False
            callbacks = self._subscribers.get(key)
            if not callbacks:
                return
            with contextlib.suppress(ValueError):
                callbacks.remove(callback)
            if not callbacks:
                del self._subscribers[key]

        return _unsubscribe

    def simulate_remote_storage_event(self, key: str | None, new_value: str | None) -> None:
        """Simulate a cross-tab ``storage`` event on local storage.

        Args:
            key: Updated/removed key name, or ``None`` to simulate ``clear()``.
            new_value: New JSON-encoded string value, or ``None`` for removal/clear.

        """
        if key is None:
            self.local.clear()
            callbacks = [cb for subs in list(self._subscribers.values()) for cb in list(subs)]
        else:
            if new_value is None:
                self.local.pop(key, None)
            else:
                self.local[key] = new_value
            callbacks = list(self._subscribers.get(key, ()))
        for callback in callbacks:
            try:
                callback(new_value)
            except Exception as err:
                _logger.warning(
                    "webcompy storage: storage event handler for key %r failed; continuing dispatch: %s",
                    key,
                    err,
                )

    def dispose(self) -> None:
        """Clear all recorded storage subscribers."""
        self._subscribers.clear()


class FakeBlobUrlPort(BlobUrlPort):
    """In-memory ``BlobUrlPort`` tracking minted and revoked Object URLs for tests.

    Attributes:
        active_urls: Set of currently live ``blob:fake://<n>`` URLs.
        revoked_urls: Ordered list of URLs passed to :meth:`revoke_object_url`.
        blobs: Mapping of URL to ``(raw_bytes, mime_type)`` payloads.

    """

    def __init__(self) -> None:
        self._counter: int = 0
        self.active_urls: set[str] = set()
        self.revoked_urls: list[str] = []
        self.blobs: dict[str, tuple[bytes, str]] = {}

    def create_object_url(
        self,
        data: bytes | bytearray | memoryview,
        mime_type: str = "application/octet-stream",
    ) -> str:
        """Mint a deterministic ``blob:fake://<n>`` URL and record its payload.

        Args:
            data: Raw binary payload to store.
            mime_type: MIME type recorded alongside the payload.

        Returns:
            Deterministic fake Object URL string.

        """
        self._counter += 1
        url = f"blob:fake://{self._counter}"
        self.blobs[url] = (bytes(data), mime_type)
        self.active_urls.add(url)
        return url

    def revoke_object_url(self, url: str) -> None:
        """Mark ``url`` as revoked and remove it from :attr:`active_urls`.

        Args:
            url: Object URL string to revoke.

        """
        if not url:
            return
        self.active_urls.discard(url)
        self.revoked_urls.append(url)


class _FakeDataTransfer:
    def __init__(self, files: tuple[LocalFile, ...]) -> None:
        self.files = files
        self.types: tuple[str, ...] = ("Files",) if files else ()


class FakeFilePort(FilePort):
    """In-memory ``FilePort`` for testing file inputs and drag-and-drop flows.

    Attributes:
        extracted_events: Ordered list of DOM events passed to :meth:`extract_files`.

    """

    def __init__(self) -> None:
        self.extracted_events: list[Any] = []
        self._staged_queue: deque[list[LocalFile]] = deque()

    def stage_files(self, files: Sequence[LocalFile]) -> None:
        """Queue a batch of files to be returned by the next fallback extraction.

        Args:
            files: Sequence of :class:`LocalFile` instances to enqueue.

        """
        self._staged_queue.append(list(files))

    @staticmethod
    def create_drop_event(
        files: Sequence[LocalFile],
        *,
        event_type: str = "drop",
    ) -> VirtualDOMEvent:
        """Construct a ``VirtualDOMEvent`` carrying ``files`` and ``dataTransfer``.

        Args:
            files: Sequence of :class:`LocalFile` objects to attach.
            event_type: Event type name (defaults to ``"drop"``).

        Returns:
            A ``VirtualDOMEvent`` populated with ``files``, ``has_files``, and
            ``dataTransfer``.

        """
        ev = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
        file_tuple = tuple(files)
        ev_any = cast("Any", ev)
        ev_any.files = file_tuple
        ev_any.has_files = bool(file_tuple)
        ev_any.dataTransfer = _FakeDataTransfer(file_tuple)
        return ev

    @staticmethod
    def _coerce_files(raw: Any) -> list[LocalFile]:
        if raw is None or isinstance(raw, (str, bytes)):
            return []
        try:
            return [item for item in raw if isinstance(item, LocalFile)]
        except TypeError:
            return []

    def extract_files(self, event: DOMEvent) -> list[LocalFile]:
        """Extract files from ``event``, its target, or the staged queue.

        Args:
            event: DOM ``change`` or ``drop`` event.

        Returns:
            List of extracted :class:`LocalFile` instances.

        """
        self.extracted_events.append(event)

        direct = self._coerce_files(getattr(event, "files", None))
        if direct:
            return direct

        dt = getattr(event, "dataTransfer", None)
        if dt is not None:
            dt_files = self._coerce_files(getattr(dt, "files", None))
            if dt_files:
                return dt_files

        for attr in ("target", "currentTarget"):
            node = getattr(event, attr, None)
            if node is not None:
                node_files = self._coerce_files(getattr(node, "files", None))
                if node_files:
                    return node_files

        if self._staged_queue:
            return self._staged_queue.popleft()

        return []

    def has_file_payload(self, event: DOMEvent) -> bool:
        """Return whether ``event`` advertises or carries files.

        Args:
            event: DOM drag or input event.

        Returns:
            ``True`` when files are attached, advertised, or queued.

        """
        explicit = getattr(event, "has_files", None)
        if isinstance(explicit, bool):
            return explicit
        if self._coerce_files(getattr(event, "files", None)):
            return True
        dt = getattr(event, "dataTransfer", None)
        if dt is not None:
            raw_types = getattr(dt, "types", None)
            if raw_types is not None and not isinstance(raw_types, (str, bytes)) and "Files" in raw_types:
                return True
            if self._coerce_files(getattr(dt, "files", None)):
                return True
        for attr in ("target", "currentTarget"):
            node = getattr(event, attr, None)
            if node is not None and self._coerce_files(getattr(node, "files", None)):
                return True
        return bool(self._staged_queue)


@dataclass(frozen=True)
class DownloadRecord:
    """Recorded client download captured by :class:`FakeDownloadPort`.

    Attributes:
        filename: Suggested filename passed to ``trigger_download``.
        data: Downloaded payload bytes (UTF-8 encoded when originally ``str``).
        mime_type: MIME media type passed to ``trigger_download``.

    """

    filename: str
    data: bytes
    mime_type: str


class FakeDownloadPort(DownloadPort):
    """In-memory ``DownloadPort`` recording triggered downloads for assertions.

    Attributes:
        downloads: Ordered list of :class:`DownloadRecord` entries.

    """

    def __init__(self) -> None:
        self.downloads: list[DownloadRecord] = []

    def trigger_download(
        self,
        data: bytes | bytearray | memoryview | str,
        filename: str,
        mime_type: str = "application/octet-stream",
    ) -> None:
        """Record a download invocation in :attr:`downloads`.

        Args:
            data: Binary buffer or text payload (UTF-8 encoded when ``str``).
            filename: Suggested download filename.
            mime_type: MIME media type for the download.

        """
        raw_bytes = data.encode("utf-8") if isinstance(data, str) else bytes(data)
        self.downloads.append(DownloadRecord(filename=filename, data=raw_bytes, mime_type=mime_type))


class FakeClipboardPort(ClipboardPort):
    """In-memory ``ClipboardPort`` recording written text for assertions.

    Args:
        fail_with: Optional exception raised by ``write_text`` without
            recording the attempted text.

    Attributes:
        noop: Always ``False`` unless overridden for testing.
        written: Ordered list of text payloads passed to ``write_text``.
        fail_with: Optional exception raised by ``write_text`` without
            recording the attempted text.

    """

    def __init__(self, *, fail_with: Exception | None = None) -> None:
        self.noop: bool = False
        self.written: list[str] = []
        self.fail_with: Exception | None = fail_with

    async def write_text(self, text: str) -> None:
        """Record text in ``written`` unless ``fail_with`` is configured.

        Args:
            text: Text to record.

        Raises:
            self.fail_with: The configured ``fail_with`` exception, without
                appending to ``written``.

        """
        if self.fail_with is not None:
            raise self.fail_with
        self.written.append(text)


class FakeIndexedDBPort(IndexedDBPort):
    """In-memory ``IndexedDBPort`` with optional byte-quota simulation for tests.

    Args:
        initial: Optional mapping of initial key-to-bytes entries.
        quota_bytes: Optional maximum total stored byte size enforced on
            :meth:`put`. Exceeding this limit raises :class:`StorageQuotaError`
            without mutating stored entries.

    Attributes:
        store: Instance-local dictionary mapping keys to stored ``bytes``.
        quota_bytes: Configured byte quota, or ``None`` when unlimited.
        closed: ``True`` after :meth:`close` has been called.
        noop: Always ``False`` unless explicitly overridden for testing.

    """

    def __init__(
        self,
        initial: Mapping[str, bytes] | None = None,
        *,
        quota_bytes: int | None = None,
    ) -> None:
        self.noop: bool = False
        self.store: dict[str, bytes] = {str(k): bytes(v) for k, v in (initial or {}).items()}
        self.quota_bytes: int | None = quota_bytes
        self.closed: bool = False

    async def get(self, key: str) -> bytes | None:
        """Read stored bytes for ``key``, or ``None`` if absent.

        Args:
            key: Storage key name.

        Returns:
            Stored ``bytes`` or ``None``.

        """
        return self.store.get(key)

    async def put(self, key: str, value: BufferLike) -> None:
        """Store binary ``value`` under ``key``, enforcing :attr:`quota_bytes`.

        Args:
            key: Storage key name.
            value: Binary payload (``bytes``, ``bytearray``, or ``memoryview``).

        Raises:
            StorageQuotaError: When writing ``value`` would cause total stored
                bytes to exceed :attr:`quota_bytes`.

        """
        raw = bytes(value)
        if self.quota_bytes is not None:
            existing_len = len(self.store.get(key, b""))
            projected = sum(len(v) for v in self.store.values()) - existing_len + len(raw)
            if projected > self.quota_bytes:
                raise StorageQuotaError(f"FakeIndexedDBPort quota exceeded ({projected} > {self.quota_bytes} bytes)")
        self.store[key] = raw

    async def delete(self, key: str) -> None:
        """Delete ``key`` from :attr:`store` if present.

        Args:
            key: Storage key name.

        """
        self.store.pop(key, None)

    async def keys(self, prefix: str = "") -> list[str]:
        """Return sorted keys matching ``prefix``.

        Args:
            prefix: Optional exact prefix filter.

        Returns:
            Sorted list of matching keys.

        """
        if not prefix:
            return sorted(self.store.keys())
        return sorted(k for k in self.store if k.startswith(prefix))

    async def clear(self, prefix: str = "") -> None:
        """Remove all keys matching ``prefix`` from :attr:`store`.

        Args:
            prefix: Optional exact prefix filter. Empty string clears all keys.

        """
        if not prefix:
            self.store.clear()
            return
        for key in [k for k in self.store if k.startswith(prefix)]:
            del self.store[key]

    def close(self) -> None:
        """Mark this fake port as closed."""
        self.closed = True
