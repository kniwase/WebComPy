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
    COOKIE_PORT_KEY,
    CUSTOM_ELEMENT_PORT_KEY,
    DOM_PORT_KEY,
    EVENT_SOURCE_PORT_KEY,
    FETCH_MIDDLEWARE_KEY,
    FETCH_PORT_KEY,
    FFI_PORT_KEY,
    HISTORY_PORT_KEY,
    HOST_PORT_KEY,
    MARKDOWN_PORT_KEY,
    MEDIA_QUERY_PORT_KEY,
    RESOURCE_PORT_KEY,
    TRANSITION_PORT_KEY,
    WEBSOCKET_PORT_KEY,
    WORKER_PORT_KEY,
)
from webcompy.ports._remote._async_scheduler import WorkerAsyncSchedulerPort
from webcompy.ports._remote._custom_element import RemoteCustomElementPort
from webcompy.ports._remote._dom import RemoteDOMPort
from webcompy.ports._remote._ffi import WorkerFFIPort
from webcompy.ports._remote._history import RemoteHistoryPort
from webcompy.ports._remote._host import WorkerHostPort
from webcompy.ports._remote._protocol import PROTOCOL_VERSION, RemoteDOMError, parse_dom_error
from webcompy.ports._remote._stubs import (
    RemoteCookiePort,
    RemoteMediaQueryPort,
    RemoteResourcePort,
    RemoteTransitionPort,
)
from webcompy.ports._remote._transport import MessagePortRemoteTransport, RemoteTransport
from webcompy.ports._remote._worker import BrokeredWorkerPort
from webcompy.utils._environment import IS_EMSCRIPTEN, IS_WORKER, _live_client_cv

if TYPE_CHECKING:
    from webcompy.app._app import WebComPyApp


class WorkerAppRenderContext(RenderContext):
    """Per-render context hosting a live ``WebComPyApp`` over ``RemoteTransport``.

    Provisions the in-worker shadow DOM, history, scheduler, FFI, host, custom
    element, and brokered peer-worker ports while deferring worker-native network
    ports (``FetchPort``, ``WebSocketPort``, ``EventSourcePort``) lazily so CPython
    tests and custom plugin overrides work without browser globals.

    Args:
        app: Application instance to render and hydrate.
        transport: Control/patch transport connected to the host renderer.
        boot_payload: Optional initial ``boot_app`` payload carrying DOM snapshots,
            optional ``hydration_data``, ``cookie_header``, and initial ``location``.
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
        self._unsub_transport: Callable[[], None] | None = None

        effective_cookie = (
            cookie_header if cookie_header is not None else str(self._boot_payload.get("cookie_header", "") or "")
        )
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
        dom_port.load_snapshot(
            self._boot_payload.get("snapshot"),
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

        self._di_scope.provide(ASYNC_SCHEDULER_PORT_KEY, WorkerAsyncSchedulerPort())
        self._di_scope.provide(DOM_PORT_KEY, dom_port)
        self._di_scope.provide(FFI_PORT_KEY, WorkerFFIPort())
        self._di_scope.provide(HISTORY_PORT_KEY, history_port)
        self._di_scope.provide(HOST_PORT_KEY, WorkerHostPort(dom_port))

        def _make_cookie_port() -> RemoteCookiePort:
            return RemoteCookiePort(self._cookie_header)

        def _make_custom_element_port() -> RemoteCustomElementPort:
            return RemoteCustomElementPort(dom_port)

        def _make_worker_port() -> BrokeredWorkerPort:
            return BrokeredWorkerPort(self._transport)

        def _make_markdown_port() -> Any:
            from webcompy.template._markdown_default import DefaultMarkdownParser

            return DefaultMarkdownParser()

        def _make_fetch_port() -> Any:
            from webcompy.ports._browser._fetch import BrowserFetchPort

            port = BrowserFetchPort()
            if self._pending_fetch_transfer:
                port.populate_from_transfer(self._pending_fetch_transfer)
                self._pending_fetch_transfer = None
            return port

        def _make_websocket_port() -> Any:
            from webcompy.ports._browser._websocket import BrowserWebSocketPort

            return BrowserWebSocketPort()

        def _make_event_source_port() -> Any:
            from webcompy.ports._browser._event_source import BrowserEventSourcePort

            return BrowserEventSourcePort()

        def _make_media_query_port() -> RemoteMediaQueryPort:
            return RemoteMediaQueryPort()

        def _make_transition_port() -> RemoteTransitionPort:
            return RemoteTransitionPort()

        def _make_resource_port() -> RemoteResourcePort:
            resource_version: str | None = None
            meta_el = dom_port.query_selector('meta[name="webcompy-resource-version"]')
            if meta_el is not None:
                raw_ver = meta_el.getAttribute("content")
                if isinstance(raw_ver, str) and raw_ver.strip():
                    resource_version = raw_ver.strip()
            return RemoteResourcePort(self._config.base_url, resource_version=resource_version)

        def _make_fetch_middleware() -> Any:
            from webcompy.ports._middleware import FetchMiddlewareRegistry

            return FetchMiddlewareRegistry()

        def _make_rpc_middleware() -> Any:
            from webcompy.rpc._middleware import RpcMiddlewareRegistry

            return RpcMiddlewareRegistry()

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

    def _on_control(self, msg: dict[str, Any], _transferred: Any) -> None:
        if self._disposed:
            return
        msg_type = msg.get("type")
        if msg_type == "ev":
            dom_port = self._dom_port
            if dom_port is None:
                return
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
            if dom_port is not None:
                with contextlib.suppress(Exception):
                    dom_port.dispose()
            self._dom_port = None
            self._history_port = None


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
