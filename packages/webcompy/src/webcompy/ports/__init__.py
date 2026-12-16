"""Environment-abstracted ports for the browser APIs the framework relies on."""

from __future__ import annotations

import importlib as _importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from webcompy.ports._async_scheduler import AsyncSchedulerPort
    from webcompy.ports._blob_url import BlobUrlPort
    from webcompy.ports._cookie import CookiePort
    from webcompy.ports._custom_element import CustomElementPort
    from webcompy.ports._dom import BoundingClientRect, DOMNode, DOMNodeList, DOMPort
    from webcompy.ports._download import DownloadPort
    from webcompy.ports._event_source import EventSourcePort
    from webcompy.ports._fetch import ByteFetchStream, FetchPort, FetchStream, Response
    from webcompy.ports._ffi import FFIPort
    from webcompy.ports._file import FilePort
    from webcompy.ports._history import HistoryPort
    from webcompy.ports._host import HostPort
    from webcompy.ports._indexed_db import IndexedDBPort, StorageQuotaError
    from webcompy.ports._keys import (
        ASYNC_SCHEDULER_PORT_KEY,
        BLOB_URL_PORT_KEY,
        COOKIE_PORT_KEY,
        CUSTOM_ELEMENT_PORT_KEY,
        DOM_PORT_KEY,
        DOWNLOAD_PORT_KEY,
        EVENT_SOURCE_PORT_KEY,
        FETCH_MIDDLEWARE_KEY,
        FETCH_PORT_KEY,
        FFI_PORT_KEY,
        FILE_PORT_KEY,
        HISTORY_PORT_KEY,
        HOST_PORT_KEY,
        INDEXED_DB_PORT_KEY,
        MARKDOWN_PORT_KEY,
        MEDIA_QUERY_PORT_KEY,
        RESOURCE_PORT_KEY,
        STORAGE_PORT_KEY,
        TRANSITION_PORT_KEY,
        WEBSOCKET_PORT_KEY,
        WORKER_PORT_KEY,
    )
    from webcompy.ports._markdown import MarkdownPort
    from webcompy.ports._media_query import MediaQueryPort
    from webcompy.ports._middleware import (
        FetchMiddleware,
        FetchMiddlewareRegistry,
        FetchNext,
        FetchRequest,
        add_fetch_middleware,
    )
    from webcompy.ports._remote import InMemoryRemoteTransport, RemoteDOMError, RemoteTransport
    from webcompy.ports._resource import ResourceNotFoundError, ResourcePort
    from webcompy.ports._storage import StorageArea, StoragePort
    from webcompy.ports._transition import TransitionPort
    from webcompy.ports._websocket import WebSocketConnection, WebSocketPort
    from webcompy.ports._worker import PeerChannelRequest, WorkerConnection, WorkerDescriptor, WorkerPort

_LAZY_ATTRS: dict[str, tuple[str, str]] = {
    "ASYNC_SCHEDULER_PORT_KEY": ("._keys", "ASYNC_SCHEDULER_PORT_KEY"),
    "BLOB_URL_PORT_KEY": ("._keys", "BLOB_URL_PORT_KEY"),
    "COOKIE_PORT_KEY": ("._keys", "COOKIE_PORT_KEY"),
    "CUSTOM_ELEMENT_PORT_KEY": ("._keys", "CUSTOM_ELEMENT_PORT_KEY"),
    "DOM_PORT_KEY": ("._keys", "DOM_PORT_KEY"),
    "DOWNLOAD_PORT_KEY": ("._keys", "DOWNLOAD_PORT_KEY"),
    "EVENT_SOURCE_PORT_KEY": ("._keys", "EVENT_SOURCE_PORT_KEY"),
    "FETCH_MIDDLEWARE_KEY": ("._keys", "FETCH_MIDDLEWARE_KEY"),
    "FETCH_PORT_KEY": ("._keys", "FETCH_PORT_KEY"),
    "FFI_PORT_KEY": ("._keys", "FFI_PORT_KEY"),
    "FILE_PORT_KEY": ("._keys", "FILE_PORT_KEY"),
    "HISTORY_PORT_KEY": ("._keys", "HISTORY_PORT_KEY"),
    "HOST_PORT_KEY": ("._keys", "HOST_PORT_KEY"),
    "INDEXED_DB_PORT_KEY": ("._keys", "INDEXED_DB_PORT_KEY"),
    "MARKDOWN_PORT_KEY": ("._keys", "MARKDOWN_PORT_KEY"),
    "MEDIA_QUERY_PORT_KEY": ("._keys", "MEDIA_QUERY_PORT_KEY"),
    "RESOURCE_PORT_KEY": ("._keys", "RESOURCE_PORT_KEY"),
    "STORAGE_PORT_KEY": ("._keys", "STORAGE_PORT_KEY"),
    "TRANSITION_PORT_KEY": ("._keys", "TRANSITION_PORT_KEY"),
    "WEBSOCKET_PORT_KEY": ("._keys", "WEBSOCKET_PORT_KEY"),
    "WORKER_PORT_KEY": ("._keys", "WORKER_PORT_KEY"),
    "AsyncSchedulerPort": ("._async_scheduler", "AsyncSchedulerPort"),
    "BlobUrlPort": ("._blob_url", "BlobUrlPort"),
    "BoundingClientRect": ("._dom", "BoundingClientRect"),
    "ByteFetchStream": ("._fetch", "ByteFetchStream"),
    "CookiePort": ("._cookie", "CookiePort"),
    "CustomElementPort": ("._custom_element", "CustomElementPort"),
    "DOMNode": ("._dom", "DOMNode"),
    "DOMNodeList": ("._dom", "DOMNodeList"),
    "DOMPort": ("._dom", "DOMPort"),
    "DownloadPort": ("._download", "DownloadPort"),
    "EventSourcePort": ("._event_source", "EventSourcePort"),
    "FFIPort": ("._ffi", "FFIPort"),
    "FetchMiddleware": ("._middleware", "FetchMiddleware"),
    "FetchMiddlewareRegistry": ("._middleware", "FetchMiddlewareRegistry"),
    "FetchNext": ("._middleware", "FetchNext"),
    "FetchPort": ("._fetch", "FetchPort"),
    "FetchRequest": ("._middleware", "FetchRequest"),
    "FetchStream": ("._fetch", "FetchStream"),
    "FilePort": ("._file", "FilePort"),
    "HistoryPort": ("._history", "HistoryPort"),
    "HostPort": ("._host", "HostPort"),
    "InMemoryRemoteTransport": ("._remote", "InMemoryRemoteTransport"),
    "IndexedDBPort": ("._indexed_db", "IndexedDBPort"),
    "MarkdownPort": ("._markdown", "MarkdownPort"),
    "MediaQueryPort": ("._media_query", "MediaQueryPort"),
    "PeerChannelRequest": ("._worker", "PeerChannelRequest"),
    "RemoteDOMError": ("._remote", "RemoteDOMError"),
    "RemoteTransport": ("._remote", "RemoteTransport"),
    "ResourceNotFoundError": ("._resource", "ResourceNotFoundError"),
    "ResourcePort": ("._resource", "ResourcePort"),
    "Response": ("._fetch", "Response"),
    "StorageArea": ("._storage", "StorageArea"),
    "StoragePort": ("._storage", "StoragePort"),
    "StorageQuotaError": ("._indexed_db", "StorageQuotaError"),
    "TransitionPort": ("._transition", "TransitionPort"),
    "WebSocketConnection": ("._websocket", "WebSocketConnection"),
    "WebSocketPort": ("._websocket", "WebSocketPort"),
    "WorkerConnection": ("._worker", "WorkerConnection"),
    "WorkerDescriptor": ("._worker", "WorkerDescriptor"),
    "WorkerPort": ("._worker", "WorkerPort"),
    "add_fetch_middleware": ("._middleware", "add_fetch_middleware"),
}


def __getattr__(name: str) -> Any:
    if name in _LAZY_ATTRS:
        mod_name, attr_name = _LAZY_ATTRS[name]
        mod = _importlib.import_module(mod_name, __name__)
        value = getattr(mod, attr_name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


__all__ = [
    "ASYNC_SCHEDULER_PORT_KEY",
    "BLOB_URL_PORT_KEY",
    "COOKIE_PORT_KEY",
    "CUSTOM_ELEMENT_PORT_KEY",
    "DOM_PORT_KEY",
    "DOWNLOAD_PORT_KEY",
    "EVENT_SOURCE_PORT_KEY",
    "FETCH_MIDDLEWARE_KEY",
    "FETCH_PORT_KEY",
    "FFI_PORT_KEY",
    "FILE_PORT_KEY",
    "HISTORY_PORT_KEY",
    "HOST_PORT_KEY",
    "INDEXED_DB_PORT_KEY",
    "MARKDOWN_PORT_KEY",
    "MEDIA_QUERY_PORT_KEY",
    "RESOURCE_PORT_KEY",
    "STORAGE_PORT_KEY",
    "TRANSITION_PORT_KEY",
    "WEBSOCKET_PORT_KEY",
    "WORKER_PORT_KEY",
    "AsyncSchedulerPort",
    "BlobUrlPort",
    "BoundingClientRect",
    "ByteFetchStream",
    "CookiePort",
    "CustomElementPort",
    "DOMNode",
    "DOMNodeList",
    "DOMPort",
    "DownloadPort",
    "EventSourcePort",
    "FFIPort",
    "FetchMiddleware",
    "FetchMiddlewareRegistry",
    "FetchNext",
    "FetchPort",
    "FetchRequest",
    "FetchStream",
    "FilePort",
    "HistoryPort",
    "HostPort",
    "InMemoryRemoteTransport",
    "IndexedDBPort",
    "MarkdownPort",
    "MediaQueryPort",
    "PeerChannelRequest",
    "RemoteDOMError",
    "RemoteTransport",
    "ResourceNotFoundError",
    "ResourcePort",
    "Response",
    "StorageArea",
    "StoragePort",
    "StorageQuotaError",
    "TransitionPort",
    "WebSocketConnection",
    "WebSocketPort",
    "WorkerConnection",
    "WorkerDescriptor",
    "WorkerPort",
    "add_fetch_middleware",
]
