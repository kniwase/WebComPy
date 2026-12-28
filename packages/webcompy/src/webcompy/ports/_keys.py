"""DI injection keys for the WebComPy port implementations."""

from __future__ import annotations

from typing import TYPE_CHECKING

from webcompy.di import InjectKey

if TYPE_CHECKING:
    from webcompy.ports._async_scheduler import AsyncSchedulerPort
    from webcompy.ports._blob_url import BlobUrlPort
    from webcompy.ports._clipboard import ClipboardPort
    from webcompy.ports._cookie import CookiePort
    from webcompy.ports._custom_element import CustomElementPort
    from webcompy.ports._dom import DOMPort
    from webcompy.ports._download import DownloadPort
    from webcompy.ports._event_source import EventSourcePort
    from webcompy.ports._fetch import FetchPort
    from webcompy.ports._ffi import FFIPort
    from webcompy.ports._file import FilePort
    from webcompy.ports._history import HistoryPort
    from webcompy.ports._host import HostPort
    from webcompy.ports._indexed_db import IndexedDBPort
    from webcompy.ports._markdown import MarkdownPort
    from webcompy.ports._media_query import MediaQueryPort
    from webcompy.ports._middleware import FetchMiddlewareRegistry
    from webcompy.ports._resource import ResourcePort
    from webcompy.ports._storage import StoragePort
    from webcompy.ports._transition import TransitionPort
    from webcompy.ports._websocket import WebSocketPort
    from webcompy.ports._worker import WorkerPort

DOM_PORT_KEY: InjectKey[DOMPort] = InjectKey("webcompy-port-dom")
"""Injection key for the ``DOMPort`` implementation."""
FFI_PORT_KEY: InjectKey[FFIPort] = InjectKey("webcompy-port-ffi")
"""Injection key for the ``FFIPort`` implementation."""
FETCH_PORT_KEY: InjectKey[FetchPort] = InjectKey("webcompy-port-fetch")
"""Injection key for the ``FetchPort`` implementation."""
COOKIE_PORT_KEY: InjectKey[CookiePort] = InjectKey("webcompy-port-cookie")
"""Injection key for the ``CookiePort`` implementation."""
STORAGE_PORT_KEY: InjectKey[StoragePort] = InjectKey("webcompy-port-storage")
"""Injection key for the ``StoragePort`` implementation."""
HISTORY_PORT_KEY: InjectKey[HistoryPort] = InjectKey("webcompy-port-history")
"""Injection key for the ``HistoryPort`` implementation."""
HOST_PORT_KEY: InjectKey[HostPort] = InjectKey("webcompy-port-host")
"""Injection key for the ``HostPort`` implementation."""
MARKDOWN_PORT_KEY: InjectKey[MarkdownPort] = InjectKey("webcompy-port-markdown")
"""Injection key for the ``MarkdownPort`` implementation."""
MEDIA_QUERY_PORT_KEY: InjectKey[MediaQueryPort] = InjectKey("webcompy-port-media-query")
"""Injection key for the ``MediaQueryPort`` implementation."""
ASYNC_SCHEDULER_PORT_KEY: InjectKey[AsyncSchedulerPort] = InjectKey("webcompy-port-async-scheduler")
"""Injection key for the ``AsyncSchedulerPort`` implementation."""
RESOURCE_PORT_KEY: InjectKey[ResourcePort] = InjectKey("webcompy-port-resource")
"""Injection key for the ``ResourcePort`` implementation."""
CUSTOM_ELEMENT_PORT_KEY: InjectKey[CustomElementPort] = InjectKey("webcompy-port-custom-element")
"""Injection key for the ``CustomElementPort`` implementation."""
EVENT_SOURCE_PORT_KEY: InjectKey[EventSourcePort] = InjectKey("webcompy-port-event-source")
"""Injection key for the ``EventSourcePort`` implementation."""
TRANSITION_PORT_KEY: InjectKey[TransitionPort] = InjectKey("webcompy-port-transition")
"""Injection key for the ``TransitionPort`` implementation."""
WEBSOCKET_PORT_KEY: InjectKey[WebSocketPort] = InjectKey("webcompy-port-websocket")
"""Injection key for the ``WebSocketPort`` implementation."""
WORKER_PORT_KEY: InjectKey[WorkerPort] = InjectKey("webcompy-port-worker")
"""Injection key for the ``WorkerPort`` implementation."""
FETCH_MIDDLEWARE_KEY: InjectKey[FetchMiddlewareRegistry] = InjectKey("webcompy-fetch-middleware")
"""Injection key for the per-context ``FetchMiddlewareRegistry``."""
BLOB_URL_PORT_KEY: InjectKey[BlobUrlPort] = InjectKey("webcompy-port-blob-url")
"""Injection key for the ``BlobUrlPort`` implementation."""
FILE_PORT_KEY: InjectKey[FilePort] = InjectKey("webcompy-port-file")
"""Injection key for the ``FilePort`` implementation."""
DOWNLOAD_PORT_KEY: InjectKey[DownloadPort] = InjectKey("webcompy-port-download")
"""Injection key for the ``DownloadPort`` implementation."""
INDEXED_DB_PORT_KEY: InjectKey[IndexedDBPort] = InjectKey("webcompy-port-indexed-db")
"""Injection key for the ``IndexedDBPort`` implementation."""
CLIPBOARD_PORT_KEY: InjectKey[ClipboardPort] = InjectKey("webcompy-port-clipboard")
"""Injection key for the ``ClipboardPort`` implementation."""
