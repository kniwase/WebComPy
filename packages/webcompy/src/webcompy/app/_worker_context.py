"""Worker-hosted ``RenderContext`` implementation running apps over ``RemoteTransport``."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable, Iterator, Mapping
from typing import TYPE_CHECKING, Any, ClassVar

from webcompy import logging as _wc_logging
from webcompy.app._render_context import RenderContext
from webcompy.components._component import _active_app_context
from webcompy.di._keys import (
    HYDRATION_DATA_KEY,
    HYDRATION_SIGNAL_DATA_KEY,
    RESOURCE_DATA_KEY,
    RPC_MIDDLEWARE_KEY,
)
from webcompy.di._scope import _active_di_scope
from webcompy.exception import WebComPyException
from webcompy.hydration._payload import deserialize_payload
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
from webcompy.ports._remote._async_scheduler import WorkerAsyncSchedulerPort
from webcompy.ports._remote._cookie import RemoteCookiePort
from webcompy.ports._remote._custom_element import RemoteCustomElementPort
from webcompy.ports._remote._dom import RemoteDOMPort
from webcompy.ports._remote._ffi import WorkerFFIPort
from webcompy.ports._remote._history import RemoteHistoryPort
from webcompy.ports._remote._host import RemoteHostPort
from webcompy.ports._remote._media_query import RemoteMediaQueryPort
from webcompy.ports._remote._protocol import PROTOCOL_VERSION, RemoteDOMError, parse_dom_error
from webcompy.ports._remote._storage import RemoteStoragePort
from webcompy.ports._remote._transition import RemoteTransitionPort
from webcompy.ports._remote._transport import MessagePortRemoteTransport, RemoteTransport
from webcompy.ports._remote._worker import BrokeredWorkerPort
from webcompy.ports._storage import StorageArea
from webcompy.router._scroll import RemoteScrollManager
from webcompy.utils._environment import IS_EMSCRIPTEN, IS_WORKER, _live_client_cv

if TYPE_CHECKING:
    from webcompy.app._app import WebComPyApp


class WorkerAppRenderContext(RenderContext):
    """Per-render context hosting a live ``WebComPyApp`` over ``RemoteTransport``.

    Provisions the in-worker shadow DOM, history, scheduler, FFI, host, custom
    element, storage, cookie, media query, resource, and brokered peer-worker
    ports while deferring non-boot-critical ports lazily so CPython tests and
    custom plugin overrides continue to take precedence.

    Args:
        app: Application instance to render and hydrate.
        transport: Control/patch transport connected to the host renderer.
        boot_payload: Optional initial ``boot_app`` payload carrying DOM snapshots
            (``body`` / ``snapshot``, ``head_snapshot``), optional ``hydration_data``,
            ``cookie`` / ``cookie_header``, ``local_storage``, ``session_storage``,
            ``storage_unavailable``, ``media``, ``defined_custom_elements``,
            ``scroll``, and initial ``location``.
        path: Optional explicit route path overriding ``boot_payload["location"]``.
        initial_theme: Optional explicit theme override.
        cookie_header: Optional ``Cookie`` header overriding ``boot_payload``.
        on_dom_error: Optional callback invoked when the host reports a ``dom_err``.

    Attributes:
        dom_errors: Structured main-thread DOM errors received over ``transport``.
        dom_port: In-worker shadow DOM port provisioned by this context.
        history_port: In-worker history port provisioned by this context.
        transport: Control transport bound to this context.

    """

    _is_live_client: ClassVar[bool] = True

    def __init__(
        self,
        app: WebComPyApp,
        transport: RemoteTransport,
        *,
        boot_payload: Mapping[str, Any] | None = None,
        path: str | None = None,
        initial_theme: Any = None,
        cookie_header: str | None = None,
        on_dom_error: Callable[[RemoteDOMError], None] | None = None,
    ) -> None:
        self._transport = transport
        self._boot_payload: dict[str, Any] = dict(boot_payload) if boot_payload is not None else {}
        self._on_dom_error = on_dom_error
        self.dom_errors: list[RemoteDOMError] = []
        self._pending_fetch_transfer: dict[str, Any] | None = None
        self._hydrated_sent = False
        self._dom_port: RemoteDOMPort | None = None
        self._history_port: RemoteHistoryPort | None = None
        self._host_port: RemoteHostPort | None = None
        self._custom_element_port: RemoteCustomElementPort | None = None
        self._transition_port: RemoteTransitionPort | None = None
        self._scroll_manager: RemoteScrollManager | None = None
        self._storage_port: RemoteStoragePort | None = None
        self._cookie_port: RemoteCookiePort | None = None
        self._media_query_port: RemoteMediaQueryPort | None = None
        self._unsub_transport: Callable[[], None] | None = None

        raw_local = self._boot_payload.get("local_storage")
        self._boot_local_storage: dict[str, str] = (
            {str(k): str(v) for k, v in raw_local.items()} if isinstance(raw_local, Mapping) else {}
        )
        raw_session = self._boot_payload.get("session_storage")
        self._boot_session_storage: dict[str, str] = (
            {str(k): str(v) for k, v in raw_session.items()} if isinstance(raw_session, Mapping) else {}
        )
        raw_unavailable = self._boot_payload.get("storage_unavailable")
        self._boot_storage_unavailable: bool | Mapping[str, bool] | None = (
            raw_unavailable if isinstance(raw_unavailable, bool | Mapping) else None
        )
        raw_media = self._boot_payload.get("media")
        self._boot_media: dict[str, bool] = (
            {
                "prefers_dark": bool(raw_media.get("prefers_dark", False)),
                "prefers_reduced_motion": bool(raw_media.get("prefers_reduced_motion", False)),
            }
            if isinstance(raw_media, Mapping)
            else {"prefers_dark": False, "prefers_reduced_motion": False}
        )
        raw_defined_ce = self._boot_payload.get("defined_custom_elements")
        self._boot_defined_ce: Mapping[str, Any] | list[str] | None = (
            raw_defined_ce if isinstance(raw_defined_ce, Mapping | list) else None
        )
        raw_scroll = self._boot_payload.get("scroll")
        self._boot_scroll: tuple[int, int] = (
            (int(raw_scroll[0]), int(raw_scroll[1]))
            if isinstance(raw_scroll, list | tuple) and len(raw_scroll) >= 2
            else (0, 0)
        )

        raw_cookie = (
            self._boot_payload.get("cookie")
            if "cookie" in self._boot_payload
            else self._boot_payload.get("cookie_header", "")
        )
        effective_cookie = cookie_header if cookie_header is not None else str(raw_cookie or "")
        super().__init__(
            app,
            path=path,
            initial_theme=initial_theme,
            cookie_header=effective_cookie,
        )

        self._bind_transfer_to_fetch_provider()
        if self._router is not None:
            with self._activate():
                self._router._resolve_history()
        self._unsub_transport = self._transport.on_control(self._on_control)

    def _bind_transfer_to_fetch_provider(self) -> None:
        if not self._pending_fetch_transfer or self._di_scope is None:
            return
        raw = self._di_scope._providers.get(FETCH_PORT_KEY)
        if raw is None:
            return
        if not callable(raw) or isinstance(raw, type):
            pop_fn = getattr(raw, "populate_from_transfer", None)
            if callable(pop_fn):
                pop_fn(self._pending_fetch_transfer)
            self._pending_fetch_transfer = None
            return

        prev_factory = raw

        def _transfer_aware_fetch_factory() -> Any:
            port = prev_factory()
            if self._pending_fetch_transfer and port is not None:
                pop_fn = getattr(port, "populate_from_transfer", None)
                if callable(pop_fn):
                    pop_fn(self._pending_fetch_transfer)
                self._pending_fetch_transfer = None
            return port

        self._di_scope.provide(FETCH_PORT_KEY, _transfer_aware_fetch_factory)  # type: ignore[type-var]

    @contextlib.contextmanager
    def _activate(self) -> Iterator[None]:
        di_scope = self._di_scope
        if di_scope is None:
            yield
            return
        di_token = _active_di_scope.set(di_scope)
        app_token = _active_app_context.set(self)
        rc_token = self._app._render_context_cv.set(self)
        lc_token = _live_client_cv.set(self.is_live_client)
        try:
            yield
        finally:
            _live_client_cv.reset(lc_token)
            self._app._render_context_cv.reset(rc_token)
            _active_app_context.reset(app_token)
            _active_di_scope.reset(di_token)

    def _register_ports(self) -> None:
        assert self._di_scope is not None
        dom_port = RemoteDOMPort(self._transport)
        self._dom_port = dom_port

        raw_head = self._boot_payload.get("head_snapshot")
        head_snapshot = raw_head if isinstance(raw_head, list | tuple) else ()
        raw_hydration = self._boot_payload.get("hydration_data")
        hydration_data = raw_hydration if isinstance(raw_hydration, str) else None
        raw_body = self._boot_payload.get("body")
        body_snapshot = raw_body if raw_body is not None else self._boot_payload.get("snapshot")
        dom_port.load_snapshot(
            body_snapshot,
            head_snapshot=head_snapshot,
            hydration_data=hydration_data,
        )

        router_mode = self._router.__mode__ if self._router else "history"
        raw_location = self._boot_payload.get("location")
        location = raw_location if isinstance(raw_location, Mapping) else None
        history_port = RemoteHistoryPort(
            dom_port,
            mode=router_mode,
            base_url=self._config.base_url,
            location=location,
        )
        self._history_port = history_port
        if self._config.scroll_restoration:
            scroll_manager = RemoteScrollManager(
                dom_port,
                router=self._router,
                initial_scroll=self._boot_scroll,
            )
            self._scroll_manager = scroll_manager
            history_port.set_scroll_manager(scroll_manager)
        host_port = RemoteHostPort(dom_port, self._transport)
        self._host_port = host_port

        self._di_scope.provide(ASYNC_SCHEDULER_PORT_KEY, WorkerAsyncSchedulerPort())
        self._di_scope.provide(DOM_PORT_KEY, dom_port)
        self._di_scope.provide(FFI_PORT_KEY, WorkerFFIPort())
        self._di_scope.provide(HISTORY_PORT_KEY, history_port)
        self._di_scope.provide(HOST_PORT_KEY, host_port)

        def _make_storage_port() -> RemoteStoragePort:
            if self._storage_port is None:
                self._storage_port = RemoteStoragePort(
                    dom_port,
                    self._transport,
                    initial_local=self._boot_local_storage,
                    initial_session=self._boot_session_storage,
                    storage_unavailable=self._boot_storage_unavailable,
                )
            return self._storage_port

        def _make_cookie_port() -> RemoteCookiePort:
            if self._cookie_port is None:
                self._cookie_port = RemoteCookiePort(self._cookie_header, dom_port=dom_port)
            return self._cookie_port

        def _make_custom_element_port() -> RemoteCustomElementPort:
            if self._custom_element_port is None:
                self._custom_element_port = RemoteCustomElementPort(
                    dom_port,
                    predefined=self._boot_defined_ce,
                )
            return self._custom_element_port

        def _make_worker_port() -> BrokeredWorkerPort:
            return BrokeredWorkerPort(self._transport)

        def _make_markdown_port() -> Any:
            from webcompy.template._markdown_default import DefaultMarkdownParser

            return DefaultMarkdownParser()

        worker_base_url: str | None = None
        if location is not None:
            raw_href = location.get("href")
            raw_origin = location.get("origin")
            if isinstance(raw_href, str) and "://" in raw_href:
                worker_base_url = raw_href
            elif isinstance(raw_origin, str) and "://" in raw_origin:
                worker_base_url = raw_origin.rstrip("/") + "/"

        def _make_fetch_port() -> Any:
            from webcompy.ports._browser._fetch import BrowserFetchPort

            port = BrowserFetchPort(base_url=worker_base_url)
            if self._pending_fetch_transfer:
                port.populate_from_transfer(self._pending_fetch_transfer)
                self._pending_fetch_transfer = None
            return port

        def _make_websocket_port() -> Any:
            from webcompy.ports._browser._websocket import BrowserWebSocketPort

            return BrowserWebSocketPort(base_url=worker_base_url)

        def _make_event_source_port() -> Any:
            from webcompy.ports._browser._event_source import BrowserEventSourcePort

            return BrowserEventSourcePort(base_url=worker_base_url)

        def _make_media_query_port() -> RemoteMediaQueryPort:
            if self._media_query_port is None:
                self._media_query_port = RemoteMediaQueryPort(
                    dark=self._boot_media["prefers_dark"],
                    reduced_motion=self._boot_media["prefers_reduced_motion"],
                )
            return self._media_query_port

        def _make_transition_port() -> RemoteTransitionPort:
            if self._transition_port is None:
                self._transition_port = RemoteTransitionPort(dom_port, self._transport)
            return self._transition_port

        def _make_resource_port() -> Any:
            from webcompy.ports._browser._resource import BrowserResourcePort

            resource_version: str | None = None
            meta_el = dom_port.query_selector('meta[name="webcompy-resource-version"]')
            if meta_el is not None:
                raw_ver = meta_el.getAttribute("content")
                if isinstance(raw_ver, str) and raw_ver.strip():
                    resource_version = raw_ver.strip()
            return BrowserResourcePort(self._config.base_url, resource_version=resource_version)

        def _make_blob_url_port() -> Any:
            from webcompy.ports._browser._blob_url import BrowserBlobUrlPort

            return BrowserBlobUrlPort()

        def _make_file_port() -> Any:
            from webcompy.ports._browser._file import BrowserFilePort

            return BrowserFilePort()

        def _make_download_port() -> Any:
            from webcompy.ports._remote._download import RemoteDownloadPort

            return RemoteDownloadPort(host_port)

        def _make_indexed_db_port() -> Any:
            from webcompy.ports._browser._indexed_db import BrowserIndexedDBPort

            return BrowserIndexedDBPort()

        def _make_fetch_middleware() -> Any:
            from webcompy.ports._middleware import FetchMiddlewareRegistry

            return FetchMiddlewareRegistry()

        def _make_rpc_middleware() -> Any:
            from webcompy.rpc._middleware import RpcMiddlewareRegistry

            return RpcMiddlewareRegistry()

        self._di_scope.provide(STORAGE_PORT_KEY, _make_storage_port)
        self._di_scope.provide(COOKIE_PORT_KEY, _make_cookie_port)
        self._di_scope.provide(CUSTOM_ELEMENT_PORT_KEY, _make_custom_element_port)
        self._di_scope.provide(WORKER_PORT_KEY, _make_worker_port)
        self._di_scope.provide(MARKDOWN_PORT_KEY, _make_markdown_port)
        self._di_scope.provide(FETCH_PORT_KEY, _make_fetch_port)
        self._di_scope.provide(WEBSOCKET_PORT_KEY, _make_websocket_port)
        self._di_scope.provide(EVENT_SOURCE_PORT_KEY, _make_event_source_port)
        self._di_scope.provide(MEDIA_QUERY_PORT_KEY, _make_media_query_port)
        self._di_scope.provide(TRANSITION_PORT_KEY, _make_transition_port)
        self._di_scope.provide(RESOURCE_PORT_KEY, _make_resource_port)
        self._di_scope.provide(BLOB_URL_PORT_KEY, _make_blob_url_port)
        self._di_scope.provide(FILE_PORT_KEY, _make_file_port)
        self._di_scope.provide(DOWNLOAD_PORT_KEY, _make_download_port)
        self._di_scope.provide(INDEXED_DB_PORT_KEY, _make_indexed_db_port)
        self._di_scope.provide(FETCH_MIDDLEWARE_KEY, _make_fetch_middleware)
        self._di_scope.provide(RPC_MIDDLEWARE_KEY, _make_rpc_middleware)

        self._load_hydration_payload()

    def _load_hydration_payload(self) -> None:
        assert self._di_scope is not None
        dom_port = self._dom_port
        if dom_port is None:
            return
        data_el = dom_port.query_selector("#__webcompy_data__")
        if data_el is None:
            return
        try:
            payload = deserialize_payload(str(data_el.textContent or ""))
            if payload is not None:
                if payload.fetches:
                    self._pending_fetch_transfer = dict(payload.fetches)
                self._di_scope.provide(HYDRATION_DATA_KEY, payload.async_results)
                self._di_scope.provide(HYDRATION_SIGNAL_DATA_KEY, payload.signals)
                self._di_scope.provide(RESOURCE_DATA_KEY, payload.resources)
        except Exception as exc:
            _wc_logging.warning(f"Failed to load hydration payload: {exc}")
        finally:
            if not getattr(data_el, "_inert", False):
                data_el.remove()

    @property
    def dom_port(self) -> RemoteDOMPort:
        """Return the shadow DOM port bound to this context."""
        self._check_disposed()
        assert self._dom_port is not None
        return self._dom_port

    @property
    def history_port(self) -> RemoteHistoryPort:
        """Return the remote history port bound to this context."""
        self._check_disposed()
        assert self._history_port is not None
        return self._history_port

    @property
    def transport(self) -> RemoteTransport:
        """Return the control transport bound to this context."""
        return self._transport

    async def render(self) -> None:
        """Hydrate or mount the root component, flush DOM patches, and send ``hydrated``."""
        self._check_disposed()
        assert self._root is not None
        assert self._dom_port is not None
        with self._activate():
            self._root._selector = self._config.selector
            await self._root._render()
            self._dom_port.flush()
            if not self._hydrated_sent:
                self._hydrated_sent = True
                self._transport.send_control({"type": "hydrated", "mismatches": len(self.hydration_report)})

    def _apply_inbound_scroll(self, msg: Mapping[str, Any]) -> None:
        raw_scroll = msg.get("scroll")
        if self._scroll_manager is not None and isinstance(raw_scroll, list | tuple) and len(raw_scroll) >= 2:
            self._scroll_manager.update_scroll(raw_scroll[0], raw_scroll[1])

    def _on_control(self, msg: dict[str, Any], _transferred: Any) -> None:
        if self._disposed:
            return
        msg_type = msg.get("type")
        if msg_type == "ev":
            dom_port = self._dom_port
            if dom_port is None:
                return
            self._apply_inbound_scroll(msg)
            hid = str(msg.get("hid", ""))
            raw_nid = msg.get("nid")
            nid = str(raw_nid) if isinstance(raw_nid, str) and raw_nid else None
            raw_target = msg.get("target_id")
            target_id = str(raw_target) if isinstance(raw_target, str) and raw_target else None
            ev_payload = msg.get("ev")
            with self._activate():
                dom_port.dispatch_event(
                    hid,
                    nid,
                    ev_payload if isinstance(ev_payload, Mapping) else None,
                    target_id=target_id,
                )
            return

        if msg_type == "popstate":
            history_port = self._history_port
            dom_port = self._dom_port
            if history_port is None or dom_port is None:
                return
            self._apply_inbound_scroll(msg)
            raw_state = msg.get("state")
            with self._activate():
                history_port.apply_popstate(
                    pathname=str(msg.get("pathname", "/") or "/"),
                    search=str(msg.get("search", "") or ""),
                    hash_str=str(msg.get("hash", "") or ""),
                    state=raw_state if isinstance(raw_state, Mapping) else None,
                )
                dom_port.flush()
            return

        if msg_type == "storage_ev":
            key_raw = msg.get("key")
            key = str(key_raw) if key_raw is not None else None
            val_raw = msg.get("new_value")
            new_value = str(val_raw) if val_raw is not None else None
            raw_area = msg.get("area", "local")
            area: StorageArea = "session" if raw_area == "session" else "local"
            with self._activate():
                if self._storage_port is not None:
                    self._storage_port.apply_storage_event(key, new_value, area=area)
                else:
                    target = self._boot_session_storage if area == "session" else self._boot_local_storage
                    if key is None:
                        target.clear()
                    elif new_value is None:
                        target.pop(key, None)
                    else:
                        target[key] = new_value
                if self._dom_port is not None:
                    self._dom_port.flush()
            return

        if msg_type == "cookie_sync":
            cookie_str = str(msg.get("cookie", "") or "")
            self._cookie_header = cookie_str
            if self._cookie_port is not None:
                with self._activate():
                    self._cookie_port.sync_cookie_header(cookie_str)
            return

        if msg_type == "media_ev":
            raw_dark = msg.get("prefers_dark")
            raw_reduced = msg.get("prefers_reduced_motion")
            dark_val = bool(raw_dark) if raw_dark is not None else None
            reduced_val = bool(raw_reduced) if raw_reduced is not None else None
            if dark_val is not None:
                self._boot_media["prefers_dark"] = dark_val
            if reduced_val is not None:
                self._boot_media["prefers_reduced_motion"] = reduced_val
            if self._media_query_port is not None:
                with self._activate():
                    self._media_query_port.update(
                        prefers_dark=dark_val,
                        prefers_reduced_motion=reduced_val,
                    )
                    if self._dom_port is not None:
                        self._dom_port.flush()
            return

        if msg_type == "clipboard_ack":
            if self._host_port is not None:
                raw_req = msg.get("req_id", 0)
                req_id = int(raw_req) if isinstance(raw_req, int | float) and not isinstance(raw_req, bool) else 0
                ok = bool(msg.get("ok", False))
                raw_err = msg.get("error")
                self._host_port.resolve_clipboard_ack(
                    req_id,
                    ok,
                    str(raw_err) if raw_err is not None else None,
                )
            return

        if msg_type == "raf2_done":
            if self._transition_port is not None:
                raw_req = msg.get("req_id", 0)
                req_id = int(raw_req) if isinstance(raw_req, int | float) and not isinstance(raw_req, bool) else 0
                with self._activate():
                    self._transition_port.handle_raf2_done(req_id)
                    if self._dom_port is not None:
                        self._dom_port.flush()
            return

        if msg_type == "q_style_res":
            if self._transition_port is not None:
                raw_req = msg.get("req_id", 0)
                req_id = int(raw_req) if isinstance(raw_req, int | float) and not isinstance(raw_req, bool) else 0
                raw_style = msg.get("style")
                with self._activate():
                    self._transition_port.handle_q_style_res(
                        req_id,
                        raw_style if isinstance(raw_style, Mapping) else None,
                    )
            return

        if msg_type == "q_rect_res":
            if self._dom_port is not None:
                raw_req = msg.get("req_id", 0)
                req_id = int(raw_req) if isinstance(raw_req, int | float) and not isinstance(raw_req, bool) else 0
                raw_rect = msg.get("rect")
                with self._activate():
                    self._dom_port.resolve_rect_query(
                        req_id,
                        raw_rect if isinstance(raw_rect, Mapping) else None,
                    )
            return

        if msg_type == "ce_ev":
            if self._custom_element_port is not None:
                raw_bid = msg.get("bid", 0)
                bid = int(raw_bid) if isinstance(raw_bid, int | float) and not isinstance(raw_bid, bool) else 0
                kind = str(msg.get("kind", "") or "")
                raw_name = msg.get("name")
                raw_val = msg.get("value")
                with self._activate():
                    self._custom_element_port.dispatch_event(
                        bid,
                        kind,
                        str(raw_name) if raw_name is not None else None,
                        str(raw_val) if raw_val is not None else None,
                    )
                    if self._dom_port is not None:
                        self._dom_port.flush()
            return

        if msg_type == "dom_err":
            err = parse_dom_error(msg)
            self.dom_errors.append(err)
            _wc_logging.error(
                f"Remote DOM error [batch={err.batch_id} op_index={err.op_index} op={err.op}] {err.name}: {err.message}"
            )
            if self._on_dom_error is not None:
                try:
                    self._on_dom_error(err)
                except Exception as exc:
                    _wc_logging.error(f"on_dom_error callback failed: {exc}")

    async def render_html(self, **kwargs: Any) -> str:
        """Render the document into an HTML string.

        Args:
            **kwargs: Keyword arguments forwarded through the render pipeline.

        Returns:
            Never returns cleanly because worker contexts render over remote DOM patches.

        Raises:
            WebComPyException: Always, because worker app contexts cannot emit HTML strings.

        """
        raise WebComPyException("render_html() is not available in the worker app render context")

    def dispose(self) -> None:
        """Dispose worker pools, detach transport listeners, and release context state."""
        if self._disposed:
            return
        dom_port = self._dom_port
        host_port = self._host_port
        transition_port = self._transition_port
        custom_element_port = self._custom_element_port
        storage_port = self._storage_port
        unsub = self._unsub_transport
        self._unsub_transport = None
        raw_worker_port = self._di_scope._providers.get(WORKER_PORT_KEY) if self._di_scope is not None else None
        try:
            super().dispose()
        finally:
            if unsub is not None:
                with contextlib.suppress(Exception):
                    unsub()
            if isinstance(raw_worker_port, BrokeredWorkerPort):
                with contextlib.suppress(Exception):
                    raw_worker_port.close_sync()
            if custom_element_port is not None:
                with contextlib.suppress(Exception):
                    custom_element_port.dispose()
            if transition_port is not None:
                with contextlib.suppress(Exception):
                    transition_port.dispose()
            if storage_port is not None:
                with contextlib.suppress(Exception):
                    storage_port.dispose()
            if host_port is not None:
                with contextlib.suppress(Exception):
                    host_port.dispose()
            if dom_port is not None:
                with contextlib.suppress(Exception):
                    dom_port.dispose()
            self._dom_port = None
            self._history_port = None
            self._host_port = None
            self._custom_element_port = None
            self._transition_port = None
            self._scroll_manager = None
            self._storage_port = None
            self._cookie_port = None
            self._media_query_port = None


async def boot_worker_app(
    app: WebComPyApp,
    transport: RemoteTransport,
    *,
    boot_payload: Mapping[str, Any] | None = None,
    on_dom_error: Callable[[RemoteDOMError], None] | None = None,
) -> WorkerAppRenderContext:
    """Await ``boot_app`` (if needed), initialize ``WorkerAppRenderContext``, and render.

    Args:
        app: Application instance to boot inside the worker context.
        transport: Connected :class:`RemoteTransport` bridging host and worker.
        boot_payload: Optional pre-supplied ``boot_app`` payload skipping the control wait.
        on_dom_error: Optional callback forwarded to :class:`WorkerAppRenderContext`.

    Returns:
        Active, hydrated :class:`WorkerAppRenderContext` ready for inbound UI events.

    Raises:
        WebComPyException: If ``boot_app`` carries an unsupported protocol version.
        BaseException: Re-raised after emitting ``worker_error`` and disposing the
            context when boot or initial render fails.

    """
    payload: Mapping[str, Any]
    if boot_payload is None:
        loop = asyncio.get_running_loop()
        boot_future: asyncio.Future[Mapping[str, Any]] = loop.create_future()

        def _on_boot_msg(msg: dict[str, Any], _transferred: Any) -> None:
            if msg.get("type") == "boot_app" and not boot_future.done():
                boot_future.set_result(msg)

        unsub = transport.on_control(_on_boot_msg)
        try:
            payload = await boot_future
        finally:
            unsub()
    else:
        payload = boot_payload

    version = payload.get("v")
    if version is not None and version != PROTOCOL_VERSION:
        err_msg = f"Unsupported remote DOM protocol version: {version!r}"
        with contextlib.suppress(Exception):
            transport.send_control({"type": "worker_error", "error": err_msg})
        raise WebComPyException(err_msg)

    ctx: WorkerAppRenderContext | None = None
    try:
        app._record_phase("run_start")
        ctx = WorkerAppRenderContext(
            app,
            transport,
            boot_payload=payload,
            on_dom_error=on_dom_error,
        )
        app._plugin_manager.call_on_app_ready(ctx)
        await ctx.render()
        return ctx
    except BaseException as exc:
        with contextlib.suppress(Exception):
            transport.send_control({"type": "worker_error", "error": str(exc)})
        if ctx is not None:
            with contextlib.suppress(Exception):
                ctx.dispose()
        raise


def run_app_worker(
    app: WebComPyApp,
    *,
    transport: RemoteTransport | None = None,
    port: Any = None,
    on_dom_error: Callable[[RemoteDOMError], None] | None = None,
) -> asyncio.Task[WorkerAppRenderContext]:
    """Start a worker-hosted application loop on the running event loop.

    Args:
        app: Application instance to boot inside the worker.
        transport: Optional explicit :class:`RemoteTransport` (e.g. for CPython tests).
        port: Optional browser ``MessagePort`` / worker ``self`` handle wrapped in
            :class:`~webcompy.ports._remote._transport.MessagePortRemoteTransport`.
        on_dom_error: Optional callback forwarded to :class:`WorkerAppRenderContext`.

    Returns:
        Scheduled asyncio task resolving to the booted :class:`WorkerAppRenderContext`.

    Raises:
        WebComPyException: If called outside a PyScript Web Worker without an explicit
            ``transport`` or ``port``.

    """
    resolved_transport: RemoteTransport
    if transport is not None:
        resolved_transport = transport
    elif port is not None:
        resolved_transport = MessagePortRemoteTransport(port)
    else:
        if not (IS_EMSCRIPTEN and IS_WORKER):
            raise WebComPyException(
                "run_app_worker() requires a PyScript Web Worker runtime or an explicit transport/port"
            )
        import js  # type: ignore[import-not-found]

        resolved_transport = MessagePortRemoteTransport(js.self)

    loop = asyncio.get_running_loop()
    return loop.create_task(
        boot_worker_app(
            app,
            resolved_transport,
            on_dom_error=on_dom_error,
        )
    )


__all__ = [
    "WorkerAppRenderContext",
    "boot_worker_app",
    "run_app_worker",
]
