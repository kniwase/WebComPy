"""Integration tests verifying live-client RenderContext activation on CPython."""

from __future__ import annotations

import asyncio
import contextvars
import json
import logging
import sys
import types
import warnings
from collections.abc import Coroutine
from dataclasses import dataclass
from typing import Any, ClassVar, cast

import pytest

from webcompy.app import RenderContext, WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.css import css
from webcompy.di._keys import (
    _COMPONENT_STORE_KEY,
    HYDRATION_DATA_KEY,
    HYDRATION_SIGNAL_DATA_KEY,
    RESOURCE_DATA_KEY,
    RPC_MIDDLEWARE_KEY,
    RPC_REGISTRY_KEY,
)
from webcompy.elements import ClientOnly, ErrorBoundary, Suspense, Teleport, div
from webcompy.elements import raw as html
from webcompy.hydration._payload import TransferPayload, deserialize_payload, serialize_payload
from webcompy.ports._async_scheduler import AsyncSchedulerPort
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
from webcompy.ports._middleware import FetchMiddlewareRegistry
from webcompy.realtime import use_event_source, use_websocket
from webcompy.router import Router
from webcompy.router._lazy import LazyComponentGenerator
from webcompy.rpc import Procedure, RpcHttpClient, RpcWsClient, StreamingProcedure
from webcompy.rpc._middleware import RpcMiddlewareRegistry
from webcompy.rpc._registry import ProcedureRegistry
from webcompy.signal import Signal, use_computed, use_state
from webcompy.template._markdown_default import DefaultMarkdownParser
from webcompy.utils import ENVIRONMENT, IS_EMSCRIPTEN, IS_WORKER, is_live_client
from webcompy.utils._environment import _get_live_client_fallback, _live_client_cv
from webcompy.worker import WebWorker, use_worker
from webcompy_server import ServerRenderContext
from webcompy_server.ports import (
    ServerCookiePort,
    ServerEventSourcePort,
    ServerWebSocketPort,
    ServerWorkerPort,
)
from webcompy_testing import (
    FakeAsyncSchedulerPort,
    FakeBrowserDOMPort,
    FakeBrowserFFIPort,
    FakeBrowserHostPort,
    FakeCustomElementPort,
    FakeEventSourcePort,
    FakeFetchPort,
    FakeHistoryPort,
    FakeMediaQueryPort,
    FakeTransitionPort,
    FakeWebSocketPort,
    InProcessWorkerPort,
    TestRenderer,
    create_test_app,
)


class _RecordingResourcePort:
    def __init__(self) -> None:
        self.preloaded: list[tuple[str, ...]] = []

    async def preload(self, paths: tuple[str, ...]) -> None:
        self.preloaded.append(tuple(paths))


class _LiveLoopSchedulerPort(AsyncSchedulerPort):
    def __init__(self) -> None:
        self.scheduled_count = 0

    def schedule(
        self,
        coro: Coroutine[Any, Any, Any],
        *,
        render: bool = False,
    ) -> asyncio.Task[Any]:
        self.scheduled_count += 1
        return asyncio.get_running_loop().create_task(coro)

    async def await_pending(self, *, only_render: bool = False) -> None:
        await asyncio.sleep(0)


class _LiveClientRenderContext(RenderContext):
    """Custom non-main-thread live-client RenderContext backed by fake ports."""

    _is_live_client: ClassVar[bool] = True

    def _register_ports(self) -> None:
        assert self._di_scope is not None
        app = self._app
        dom_port = getattr(app, "_test_dom_port", None) or FakeBrowserDOMPort()
        if dom_port.query_selector("#webcompy-app") is None:
            mount = dom_port.create_element("div")
            mount.setAttribute("id", "webcompy-app")
            dom_port._body.appendChild(mount)

        router_mode = self._router.__mode__ if self._router else "history"
        self._di_scope.provide(DOM_PORT_KEY, dom_port)
        self._di_scope.provide(
            ASYNC_SCHEDULER_PORT_KEY,
            getattr(app, "_test_scheduler_port", None) or FakeAsyncSchedulerPort(),
        )
        self._di_scope.provide(FFI_PORT_KEY, FakeBrowserFFIPort())
        self._di_scope.provide(HISTORY_PORT_KEY, FakeHistoryPort(mode=router_mode))
        self._di_scope.provide(HOST_PORT_KEY, FakeBrowserHostPort(dom_port))
        self._di_scope.provide(CUSTOM_ELEMENT_PORT_KEY, FakeCustomElementPort())
        self._di_scope.provide(MEDIA_QUERY_PORT_KEY, FakeMediaQueryPort())
        self._di_scope.provide(TRANSITION_PORT_KEY, FakeTransitionPort())
        self._di_scope.provide(COOKIE_PORT_KEY, ServerCookiePort(self._cookie_header))
        self._di_scope.provide(
            EVENT_SOURCE_PORT_KEY,
            getattr(app, "_test_event_source_port", None) or FakeEventSourcePort(),
        )
        self._di_scope.provide(
            FETCH_PORT_KEY,
            getattr(app, "_test_fetch_port", None) or FakeFetchPort(),
        )
        self._di_scope.provide(
            WEBSOCKET_PORT_KEY,
            getattr(app, "_test_websocket_port", None) or FakeWebSocketPort(),
        )
        self._di_scope.provide(
            WORKER_PORT_KEY,
            getattr(app, "_test_worker_port", None) or InProcessWorkerPort(),
        )
        self._di_scope.provide(
            RESOURCE_PORT_KEY,
            getattr(app, "_test_resource_port", None) or _RecordingResourcePort(),
        )
        self._di_scope.provide(MARKDOWN_PORT_KEY, DefaultMarkdownParser())
        self._di_scope.provide(FETCH_MIDDLEWARE_KEY, FetchMiddlewareRegistry())
        self._di_scope.provide(RPC_MIDDLEWARE_KEY, RpcMiddlewareRegistry())

        data_el = dom_port.query_selector("#__webcompy_data__")
        if data_el is None and hasattr(dom_port, "_body"):
            for i in range(dom_port._body.childNodes.length):
                child = dom_port._body.childNodes[i]
                if getattr(child, "getAttribute", None) and child.getAttribute("id") == "__webcompy_data__":
                    data_el = child
                    break
        if data_el is not None:
            payload = deserialize_payload(str(data_el.textContent))
            if payload is not None:
                self._di_scope.provide(HYDRATION_DATA_KEY, payload.async_results)
                self._di_scope.provide(HYDRATION_SIGNAL_DATA_KEY, payload.signals)
                self._di_scope.provide(RESOURCE_DATA_KEY, payload.resources)
            data_el.remove()


@pytest.fixture
def pyscript_window_trap(monkeypatch: pytest.MonkeyPatch) -> None:
    """Install a fake pyscript module whose context.window fails immediately if accessed."""

    class _ContextTrap:
        @property
        def window(self) -> Any:
            raise AssertionError("pyscript.context.window must not be accessed")

    trap_mod = types.ModuleType("pyscript")
    cast("Any", trap_mod).context = _ContextTrap()
    monkeypatch.setitem(sys.modules, "pyscript", trap_mod)


@dataclass
class _WorkerParams:
    value: int


@dataclass
class _StreamParams:
    count: int


_DOUBLE_PROC = Procedure("double", _WorkerParams, int)
_STREAM_PROC = StreamingProcedure("stream_nums", _StreamParams, int)


class _NoopFakeFetchPort(FakeFetchPort):
    noop: bool = True


class TestLiveClientContextCPython:
    @pytest.mark.asyncio
    async def test_hydration_and_head_and_error_boundary_without_window(
        self,
        pyscript_window_trap: None,
    ) -> None:
        assert ENVIRONMENT == "server"
        assert IS_EMSCRIPTEN is False
        assert IS_WORKER is False
        assert is_live_client() is False

        client_only_calls: list[str] = []
        observed_initial: list[str] = []
        rx_color = Signal("blue")
        rx_rule = css(color="var(--rx-color)")

        @define_component()
        async def AsyncLiveChild(context: Any) -> Any:
            await asyncio.sleep(0)
            return html.P({"data-testid": "async-child"}, "resolved")

        @define_component()
        def BombChild(context: Any) -> Any:
            raise ValueError("live boundary error")

        @define_component()
        def LiveRoot(context: Any) -> Any:
            state = use_state("s", lambda: "init")
            observed_initial.append(state.value)
            return div(id="live-root", cls=["box", rx_rule], style={"--rx-color": rx_color})[
                ClientOnly(
                    children=lambda: client_only_calls.append("client") or html.SPAN({}, "client-only-live"),
                    fallback=lambda: html.SPAN({}, "ssr-fallback"),
                ),
                Suspense(
                    fallback=lambda: html.P({}, "suspense-pending"),
                    children=lambda: AsyncLiveChild(None),
                ),
                Teleport({"to": "body"}, html.DIV({"id": "live-teleport"}, "teleported")),
                ErrorBoundary(
                    children=lambda: BombChild(None),
                    fallback=lambda err, _reset: html.P({"id": "eb-fallback"}, str(err)),
                ),
            ]

        dom_port = FakeBrowserDOMPort()
        mount = dom_port.create_element("div")
        mount.setAttribute("id", "webcompy-app")
        dom_port._body.appendChild(mount)

        payload_el = dom_port.create_element("script")
        payload_el.setAttribute("id", "__webcompy_data__")
        payload_el.textContent = serialize_payload(
            TransferPayload(signals={f"{LiveRoot._id}#0": {"s": "hydrated-val"}})
        )
        dom_port._body.appendChild(payload_el)

        app = WebComPyApp(
            root_component=LiveRoot,
            config=WebComPyAppConfig(hydrate=True),
            _render_context_class=_LiveClientRenderContext,
        )
        cast("Any", app)._test_dom_port = dom_port
        assert app._hydrate is False

        theme_sig = Signal("light")
        ctx = app.create_render_context("/")
        try:
            assert app._hydrate is True
            assert is_live_client() is True

            assert ctx._root is not None
            ctx.set_html_attr("data-theme", use_computed(lambda: theme_sig.value))
            ctx.set_title("Live Title")

            await ctx._root._render()
            scheduler = cast("Any", ctx._di_scope).inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.drain()

            assert client_only_calls == ["client"]
            assert observed_initial == ["hydrated-val"]
            assert dom_port.query_selector("#live-teleport") is not None
            eb_node = dom_port.query_selector("#eb-fallback")
            assert eb_node is not None
            assert eb_node.getAttribute("data-webcompy-error-fallback") is None

            html_el = dom_port.query_selector("html")
            assert html_el is not None
            assert html_el.getAttribute("data-theme") == "light"
            theme_sig.value = "dark"
            assert html_el.getAttribute("data-theme") == "dark"

            live_root = dom_port.query_selector("#live-root")
            assert live_root is not None
            assert "--rx-color: blue;" in (live_root.getAttribute("style") or "")
            class_attr = live_root.getAttribute("class")
            assert class_attr is not None and str(rx_rule) in class_attr.split()
            critical_el = dom_port.query_selector("style[data-webcompy-css]")
            assert critical_el is not None
            critical_before = critical_el.textContent or ""
            assert "@layer app" in critical_before
            assert f".{rx_rule}" in critical_before
            assert dom_port.query_selector("style[data-webcompy-cid]") is None
            assert dom_port.query_selector("style[data-webcompy-cid-rx]") is None
            rx_color.value = "crimson"
            assert "--rx-color: crimson;" in (live_root.getAttribute("style") or "")
            assert (critical_el.textContent or "") == critical_before
            assert ctx._root._head_element._callback_consumers != {}
        finally:
            ctx.dispose()

        assert is_live_client() is False
        assert app._hydrate is False
        assert dom_port.query_selector("style[data-webcompy-cid]") is None
        assert dom_port.query_selector("style[data-webcompy-cid-rx]") is None

    @pytest.mark.asyncio
    async def test_app_hydrate_override_respected_inside_live_client(
        self,
        pyscript_window_trap: None,
    ) -> None:
        @define_component()
        def MinimalRoot(context: Any) -> Any:
            return html.DIV({}, "ok")

        app = create_test_app(root_component=MinimalRoot)
        app._render_context_class = _LiveClientRenderContext
        assert app._hydrate is False

        app._hydrate = False
        ctx = app.create_render_context("/")
        try:
            assert is_live_client() is True
            assert app._hydrate is False
        finally:
            ctx.dispose()

    def test_profile_summary_and_router_preload_avoid_window(
        self,
        pyscript_window_trap: None,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        @define_component()
        def HomePage(context: Any) -> Any:
            return html.DIV({}, "home")

        router = Router(
            {
                "path": "/",
                "component": HomePage,
                "resources": ["docs/intro.md"],
            },
            preload=False,
        )
        app = WebComPyApp(
            root_component=HomePage,
            router=router,
            config=WebComPyAppConfig(profile=True, hydrate=False),
            _render_context_class=_LiveClientRenderContext,
        )
        resource_port = _RecordingResourcePort()
        cast("Any", app)._test_resource_port = resource_port

        caplog.set_level(logging.INFO, logger="uvicorn")
        ctx = app.create_render_context("/")
        try:
            app._record_phase("init_start")
            app._record_phase("run_done")
            app._emit_profile_summary()
            assert any("[WebComPy Profile]" in rec.message for rec in caplog.records)

            lazy_gen = LazyComponentGenerator("nonexistent.module.missing:Page", __file__)
            caplog.clear()
            caplog.set_level(logging.WARNING, logger="uvicorn")
            lazy_gen._preload()
            assert lazy_gen._resolve_error is True
            assert any("Failed to preload lazy route" in rec.message for rec in caplog.records)

            assert ctx._router is not None
            ctx._router.preload_route("/")
            scheduler = cast("Any", ctx._di_scope).inject(ASYNC_SCHEDULER_PORT_KEY)
            asyncio.run(scheduler.drain())
            assert resource_port.preloaded == [("docs/intro.md",)]
        finally:
            ctx.dispose()

    @pytest.mark.asyncio
    async def test_realtime_rpc_worker_composables_activate_in_live_client_and_skip_in_ssr(
        self,
        pyscript_window_trap: None,
    ) -> None:
        @define_component()
        def LiveCompoRoot(context: Any) -> Any:
            return html.DIV({}, "root")

        math_worker = WebWorker("math-live", script="/w.py")

        @math_worker.bind(_DOUBLE_PROC)
        def _double(p: _WorkerParams) -> int:
            return p.value * 2

        worker_port = InProcessWorkerPort()
        worker_port.register(math_worker)
        es_port = FakeEventSourcePort()
        ws_port = FakeWebSocketPort()
        fetch_port = FakeFetchPort()
        fetch_port._streams[("POST", "/_webcompy-rpc")] = [
            f"event: item\ndata: {json.dumps({'data': 7, 'meta': None})}\n\nevent: done\ndata: null\n\n"
        ]
        fetch_port._streams[("POST", "/events-post")] = ["event: message\ndata: post-ok\n\n"]
        live_scheduler = _LiveLoopSchedulerPort()

        app = WebComPyApp(
            root_component=LiveCompoRoot,
            config=WebComPyAppConfig(hydrate=False),
            _render_context_class=_LiveClientRenderContext,
        )
        cast("Any", app)._test_worker_port = worker_port
        cast("Any", app)._test_event_source_port = es_port
        cast("Any", app)._test_websocket_port = ws_port
        cast("Any", app)._test_fetch_port = fetch_port
        cast("Any", app)._test_scheduler_port = live_scheduler

        ctx = app.create_render_context("/")
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                es = use_event_source("/events")
                es_post = use_event_source("/events-post", method="POST")
                ws = use_websocket("wss://example.com/ws")
                ws_rpc = RpcWsClient("wss://example.com/rpc-ws")
                rpc_stream = _STREAM_PROC(RpcHttpClient(), _StreamParams(count=1))
                w_client = use_worker(math_worker)

                ssr_warnings = [
                    str(w.message)
                    for w in caught
                    if "outside the browser" in str(w.message) or "during SSR" in str(w.message)
                ]
                assert ssr_warnings == []
                assert live_scheduler.scheduled_count >= 1
                assert ("/events", ("message",)) in es_port.open_connections
                assert ("wss://example.com/ws", ()) in ws_port.open_connections
                assert ("wss://example.com/rpc-ws", ()) in ws_port.open_connections
                assert ws_rpc._ssr is False
                assert (await es_post.__anext__()).data == "post-ok"
                assert await _DOUBLE_PROC(w_client, _WorkerParams(value=6)) == 12
                assert [item async for item in rpc_stream] == [7]
                es.close()
                es_post.close()
                ws.close()
                ws_rpc.close()
                await w_client.close()
        finally:
            ctx.dispose()

        ssr_app = create_test_app(root_component=LiveCompoRoot)
        ssr_ctx = ssr_app.create_render_context("/")
        try:
            assert is_live_client() is False
            with warnings.catch_warnings(record=True) as caught_ssr:
                warnings.simplefilter("always")
                es_ssr = use_event_source("/events")
                es_post_ssr = use_event_source("/events-post", method="POST")
                ws_ssr = use_websocket("wss://example.com/ws")
                ws_rpc_ssr = RpcWsClient()
                stream_ssr = _STREAM_PROC(RpcHttpClient(), _StreamParams(count=1))
                worker_ssr = use_worker(math_worker)

                assert ws_rpc_ssr._ssr is True
                assert worker_ssr.closed is True
                assert worker_port.spawn_calls == ["math-live"]
                assert len(caught_ssr) >= 6
                es_ssr.close()
                es_post_ssr.close()
                ws_ssr.close()
                stream_ssr.close()
        finally:
            ssr_ctx.dispose()

    @pytest.mark.asyncio
    async def test_live_client_does_not_short_circuit_even_if_port_reports_noop(
        self,
        pyscript_window_trap: None,
    ) -> None:
        @define_component()
        def NoopPortRoot(context: Any) -> Any:
            return html.DIV({}, "root")

        math_worker = WebWorker("noop-check", script="/w.py")

        app = WebComPyApp(
            root_component=NoopPortRoot,
            config=WebComPyAppConfig(hydrate=False),
            _render_context_class=_LiveClientRenderContext,
        )
        cast("Any", app)._test_scheduler_port = _LiveLoopSchedulerPort()
        ctx = app.create_render_context("/")
        try:
            noop_worker = ServerWorkerPort()
            noop_es = ServerEventSourcePort()
            noop_ws = ServerWebSocketPort()
            noop_fetch = _NoopFakeFetchPort()
            noop_fetch._streams[("POST", "/_webcompy-rpc")] = [
                f"event: item\ndata: {json.dumps({'data': 1, 'meta': None})}\n\nevent: done\ndata: null\n\n"
            ]
            noop_fetch._streams[("POST", "/events-post")] = ["event: message\ndata: noop-post-ok\n\n"]
            assert noop_worker.noop is True
            assert noop_es.noop is True
            assert noop_ws.noop is True
            assert noop_fetch.noop is True

            cast("Any", ctx._di_scope).provide(WORKER_PORT_KEY, noop_worker)
            cast("Any", ctx._di_scope).provide(EVENT_SOURCE_PORT_KEY, noop_es)
            cast("Any", ctx._di_scope).provide(WEBSOCKET_PORT_KEY, noop_ws)
            cast("Any", ctx._di_scope).provide(FETCH_PORT_KEY, noop_fetch)
            cast("Any", ctx._di_scope).provide(RPC_REGISTRY_KEY, ProcedureRegistry())
            assert isinstance(cast("Any", ctx._di_scope).inject(_COMPONENT_STORE_KEY), object)

            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                es = use_event_source("/events")
                es_post = use_event_source("/events-post", method="POST")
                ws = use_websocket("wss://example.com/ws")
                ws_rpc = RpcWsClient("wss://example.com/rpc-ws")
                rpc_stream = _STREAM_PROC(RpcHttpClient(), _StreamParams(count=1))
                w_client = use_worker(math_worker)

                ssr_warnings = [
                    str(w.message)
                    for w in caught
                    if "outside the browser" in str(w.message) or "during SSR" in str(w.message)
                ]
                assert ssr_warnings == []
                assert ws_rpc._ssr is False
                assert w_client._session is not None
                es.close()
                es_post.close()
                ws.close()
                ws_rpc.close()
                rpc_stream.close()
                await asyncio.sleep(0)
        finally:
            ctx.dispose()

    def test_empty_contextvar_fallback_and_isolated_server_and_test_renderer(
        self,
        pyscript_window_trap: None,
    ) -> None:
        observed_test_renderer: list[bool] = []

        @define_component()
        def LiveDummyRoot(context: Any) -> Any:
            return html.DIV({}, "live")

        @define_component()
        def ProbeComp(context: Any) -> Any:
            observed_test_renderer.append(is_live_client())
            return html.DIV({}, "probe")

        live_app = create_test_app(root_component=LiveDummyRoot)
        live_app._render_context_class = _LiveClientRenderContext
        live_ctx = live_app.create_render_context("/")
        try:
            assert is_live_client() is True
            assert _get_live_client_fallback() is True

            def _worker_js_callback() -> bool:
                assert _live_client_cv.get() is None
                return is_live_client()

            blank_ctx = contextvars.Context()
            assert blank_ctx.run(_worker_js_callback) is True

            with TestRenderer.render(ProbeComp):
                assert observed_test_renderer == [False]
                assert is_live_client() is True

            ssr_app = create_test_app(root_component=ProbeComp)

            def _isolated_ssr() -> tuple[bool, bool]:
                s_ctx = ssr_app.create_render_context("/")
                try:
                    assert isinstance(s_ctx, ServerRenderContext)
                    return s_ctx.is_live_client, is_live_client()
                finally:
                    s_ctx.dispose()

            assert contextvars.Context().run(_isolated_ssr) == (False, False)
            assert is_live_client() is True
        finally:
            live_ctx.dispose()

        assert _get_live_client_fallback() is False
        assert is_live_client() is False
