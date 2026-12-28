"""Server-side render context wiring all server ports."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from webcompy.app._render_context import RenderContext
from webcompy.ports._keys import (
    ASYNC_SCHEDULER_PORT_KEY,
    BLOB_URL_PORT_KEY,
    CLIPBOARD_PORT_KEY,
    COOKIE_PORT_KEY,
    CUSTOM_ELEMENT_PORT_KEY,
    DOM_PORT_KEY,
    DOWNLOAD_PORT_KEY,
    EVENT_SOURCE_PORT_KEY,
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
from webcompy_server._html import generate_html
from webcompy_server.ports._async_scheduler import ServerAsyncSchedulerPort
from webcompy_server.ports._dom import ServerDOMPort
from webcompy_server.ports._fetch import ServerFetchPort
from webcompy_server.ports._ffi import ServerFFIPort
from webcompy_server.ports._history import ServerHistoryPort
from webcompy_server.ports._host import ServerHostPort
from webcompy_server.ports._resource import _RecordingResourcePortAdapter

if TYPE_CHECKING:
    from collections.abc import Callable


class ServerRenderContext(RenderContext):
    """Server-side ``RenderContext`` that provides server port implementations."""

    _lazy_cookie_factory: Callable[[], Any] | None = None

    def _register_ports(self) -> None:
        from webcompy.di._keys import RPC_MIDDLEWARE_KEY
        from webcompy.ports._keys import FETCH_MIDDLEWARE_KEY

        assert self._di_scope is not None
        router_mode = self._router.__mode__ if self._router else "history"
        override_scheduler = getattr(self._app, "_test_async_scheduler_port", None)
        if override_scheduler is not None:
            self._di_scope.provide(ASYNC_SCHEDULER_PORT_KEY, override_scheduler)
        else:
            self._di_scope.provide(ASYNC_SCHEDULER_PORT_KEY, ServerAsyncSchedulerPort())
        self._di_scope.provide(DOM_PORT_KEY, ServerDOMPort())
        fetch_prototype = self._app._server_fetch_port or ServerFetchPort()
        self._di_scope.provide(
            FETCH_PORT_KEY,
            fetch_prototype._clone_for_context(forwarded_headers=self._request_headers or None),
        )
        resource_prototype = getattr(self._app, "_server_resource_port", None)
        if resource_prototype is not None:
            if callable(getattr(resource_prototype, "fresh", None)) and callable(
                getattr(resource_prototype, "get_recorded_resources", None)
            ):
                self._di_scope.provide(RESOURCE_PORT_KEY, resource_prototype.fresh())
            else:
                self._di_scope.provide(RESOURCE_PORT_KEY, _RecordingResourcePortAdapter(resource_prototype))
        self._di_scope.provide(FFI_PORT_KEY, ServerFFIPort())
        self._di_scope.provide(HISTORY_PORT_KEY, ServerHistoryPort(mode=router_mode))
        self._di_scope.provide(HOST_PORT_KEY, ServerHostPort())

        def _make_cookie_port():
            from webcompy_server.ports._cookie import ServerCookiePort

            return ServerCookiePort(self._cookie_header)

        def _make_custom_element_port():
            from webcompy_server.ports._custom_element import ServerCustomElementPort

            return ServerCustomElementPort()

        def _make_event_source_port():
            from webcompy_server.ports._event_source import ServerEventSourcePort

            return ServerEventSourcePort()

        def _make_markdown_port():
            from webcompy.template._markdown_default import DefaultMarkdownParser

            return DefaultMarkdownParser()

        def _make_media_query_port():
            from webcompy_server.ports._media_query import ServerMediaQueryPort

            return ServerMediaQueryPort()

        def _make_storage_port():
            from webcompy_server.ports._storage import ServerStoragePort

            return ServerStoragePort()

        def _make_transition_port():
            from webcompy_server.ports._transition import ServerTransitionPort

            return ServerTransitionPort()

        def _make_websocket_port():
            from webcompy_server.ports._websocket import ServerWebSocketPort

            return ServerWebSocketPort()

        def _make_worker_port():
            from webcompy_server.ports._worker import ServerWorkerPort

            return ServerWorkerPort()

        def _make_blob_url_port():
            from webcompy_server.ports._blob_url import ServerBlobUrlPort

            return ServerBlobUrlPort()

        def _make_file_port():
            from webcompy_server.ports._file import ServerFilePort

            return ServerFilePort()

        def _make_download_port():
            from webcompy_server.ports._download import ServerDownloadPort

            return ServerDownloadPort()

        def _make_clipboard_port():
            from webcompy_server.ports._clipboard import ServerClipboardPort

            return ServerClipboardPort()

        def _make_indexed_db_port():
            from webcompy_server.ports._indexed_db import ServerIndexedDBPort

            return ServerIndexedDBPort()

        def _make_fetch_middleware():
            from webcompy.ports._middleware import FetchMiddlewareRegistry

            return FetchMiddlewareRegistry()

        def _make_rpc_middleware():
            from webcompy.rpc._middleware import RpcMiddlewareRegistry

            return RpcMiddlewareRegistry()

        self._lazy_cookie_factory = _make_cookie_port
        self._di_scope.provide(COOKIE_PORT_KEY, _make_cookie_port)
        self._di_scope.provide(CUSTOM_ELEMENT_PORT_KEY, _make_custom_element_port)
        self._di_scope.provide(EVENT_SOURCE_PORT_KEY, _make_event_source_port)
        self._di_scope.provide(MARKDOWN_PORT_KEY, _make_markdown_port)
        self._di_scope.provide(MEDIA_QUERY_PORT_KEY, _make_media_query_port)
        self._di_scope.provide(STORAGE_PORT_KEY, _make_storage_port)
        self._di_scope.provide(TRANSITION_PORT_KEY, _make_transition_port)
        self._di_scope.provide(WEBSOCKET_PORT_KEY, _make_websocket_port)
        self._di_scope.provide(WORKER_PORT_KEY, _make_worker_port)
        self._di_scope.provide(BLOB_URL_PORT_KEY, _make_blob_url_port)
        self._di_scope.provide(FILE_PORT_KEY, _make_file_port)
        self._di_scope.provide(DOWNLOAD_PORT_KEY, _make_download_port)
        from webcompy.di._scope import DIScope

        _parent_scope = getattr(self._di_scope, "_parent", None)
        _has_parent_clipboard = False
        while isinstance(_parent_scope, DIScope):
            if CLIPBOARD_PORT_KEY in _parent_scope._providers:
                _has_parent_clipboard = True
                break
            _parent_scope = _parent_scope._parent
        _local_providers = getattr(self._di_scope, "_providers", None)
        _has_local_clipboard = isinstance(_local_providers, dict) and CLIPBOARD_PORT_KEY in _local_providers
        if not _has_parent_clipboard and not _has_local_clipboard:
            self._di_scope.provide(CLIPBOARD_PORT_KEY, _make_clipboard_port)
        self._di_scope.provide(INDEXED_DB_PORT_KEY, _make_indexed_db_port)
        self._di_scope.provide(FETCH_MIDDLEWARE_KEY, _make_fetch_middleware)
        self._di_scope.provide(RPC_MIDDLEWARE_KEY, _make_rpc_middleware)

    async def render_html(self, **kwargs: Any) -> str:
        """Render the application to an HTML string.

        Args:
            **kwargs: Forwarded to ``generate_html``.

        Returns:
            Rendered HTML string.

        """
        return await generate_html(self, **kwargs)

    def get_pending_set_cookie_headers(self) -> list[str]:
        """Collect pending ``Set-Cookie`` header values.

        Returns:
            List of serialized ``Set-Cookie`` header strings pending for the response.

        """
        self._check_disposed()
        assert self._di_scope is not None
        if (
            self._lazy_cookie_factory is not None
            and self._di_scope._providers.get(COOKIE_PORT_KEY) is self._lazy_cookie_factory
        ):
            return []
        port = self._di_scope.inject(COOKIE_PORT_KEY, default=None)
        if port is None:
            return []
        from webcompy_server.ports._cookie import ServerCookiePort

        if isinstance(port, ServerCookiePort):
            return port.get_pending_set_cookie_headers()
        return []
