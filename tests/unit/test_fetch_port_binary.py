"""Unit tests for binary network port extensions, middleware, and SSR exclusion."""

from __future__ import annotations

import contextlib
from types import SimpleNamespace
from typing import Any, cast

import pytest

from webcompy.ports import ByteFetchStream, FetchRequest, Response
from webcompy.ports._browser import _fetch as browser_fetch_mod
from webcompy.ports._browser import _globals as browser_globals_mod
from webcompy.ports._browser import _websocket as browser_ws_mod
from webcompy.ports._middleware import FetchMiddlewareRegistry, _MiddlewareFetchPort
from webcompy.rpc import WCPB_FRAME_MEDIA_TYPE, WCPB_STREAM_MEDIA_TYPE
from webcompy_server.ports._fetch import ServerFetchPort
from webcompy_testing import FakeFetchPort, FakeWebSocketPort


class _FakeHeaders:
    def __init__(self, initial: dict[str, str] | None = None) -> None:
        self._items = dict(initial or {})

    def set(self, k: str, v: str) -> None:
        self._items[k] = v

    def keys(self) -> list[str]:
        return list(self._items.keys())

    def values(self) -> list[str]:
        return list(self._items.values())


class _FakeHeadersCtor:
    @staticmethod
    def new() -> _FakeHeaders:
        return _FakeHeaders()


class _FakeUint8ArrayCtor:
    @staticmethod
    def new(val: Any) -> bytes:
        return bytes(val)


class _FakeAbortController:
    def __init__(self) -> None:
        self.aborted = False
        self.signal = "signal"

    def abort(self) -> None:
        self.aborted = True


class _FakeAbortControllerCtor:
    def __init__(self) -> None:
        self.instances: list[_FakeAbortController] = []

    def new(self) -> _FakeAbortController:
        ctrl = _FakeAbortController()
        self.instances.append(ctrl)
        return ctrl


class _FakeReader:
    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = list(chunks)
        self.cancelled = False

    async def read(self) -> SimpleNamespace:
        if not self._chunks:
            return SimpleNamespace(done=True, value=None)
        return SimpleNamespace(done=False, value=self._chunks.pop(0))

    def cancel(self) -> None:
        self.cancelled = True


def test_resolve_web_globals_exposes_uint8array_in_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_js = SimpleNamespace(
        fetch=object(),
        Headers=object(),
        AbortController=object(),
        TextDecoder=object(),
        Uint8Array=object(),
        WebSocket=object(),
        EventSource=object(),
        location=None,
    )
    fake_pyodide_ffi = SimpleNamespace(create_proxy=lambda fn: fn, to_js=lambda v: v, jsnull=None)

    def _fake_import(name: str) -> Any:
        if name == "js":
            return fake_js
        if name == "pyodide.ffi":
            return fake_pyodide_ffi
        raise ImportError(name)

    monkeypatch.setattr(browser_globals_mod, "import_module", _fake_import)
    resolved = browser_globals_mod._resolve_web_globals(
        "BrowserFetchPort",
        environment="other",
        is_emscripten=True,
        is_worker=True,
        raw_browser=None,
    )
    assert resolved.Uint8Array is fake_js.Uint8Array


@pytest.mark.asyncio
async def test_browser_fetch_port_binary_fast_path_and_stream_bytes(monkeypatch: pytest.MonkeyPatch) -> None:
    abort_ctor = _FakeAbortControllerCtor()
    calls: list[dict[str, Any]] = []
    clone_called = False
    text_called = False
    reader = _FakeReader([b"\x00\xff", b"\x80\x81"])

    class _FakeResponse:
        status = 200
        statusText = "OK"
        ok = True
        headers = _FakeHeaders({"content-type": WCPB_FRAME_MEDIA_TYPE})
        body = SimpleNamespace(getReader=lambda: reader)

        def clone(self) -> Any:
            nonlocal clone_called
            clone_called = True
            return self

        async def text(self) -> str:
            nonlocal text_called
            text_called = True
            return ""

        async def arrayBuffer(self) -> bytes:
            return b"\x00\xffWCPB"

    async def _fake_fetch(url: str, **kwargs: Any) -> _FakeResponse:
        calls.append({"url": url, **kwargs})
        return _FakeResponse()

    fake_browser = SimpleNamespace(
        fetch=_fake_fetch,
        Headers=_FakeHeadersCtor,
        AbortController=abort_ctor,
        TextDecoder=SimpleNamespace(new=lambda enc: None),
        Uint8Array=_FakeUint8ArrayCtor,
        pyodide=SimpleNamespace(ffi=SimpleNamespace(to_js=lambda v: v)),
    )
    monkeypatch.setattr(browser_fetch_mod, "ENVIRONMENT", "browser-main")
    monkeypatch.setattr(browser_fetch_mod, "IS_EMSCRIPTEN", True)
    monkeypatch.setattr(browser_fetch_mod, "IS_WORKER", False)
    monkeypatch.setattr(browser_fetch_mod, "_raw_browser", fake_browser)

    port = browser_fetch_mod.BrowserFetchPort()
    res = await port.fetch("/_webcompy-rpc", method="POST", body=b"\x01\x02")
    assert res.content == b"\x00\xffWCPB"
    assert res.text == ""
    assert not clone_called
    assert not text_called
    assert calls[0]["body"] == b"\x01\x02"

    stream = await port.stream_bytes("/_webcompy-rpc", method="POST", body=b"req")
    assert isinstance(stream, ByteFetchStream)
    first = await stream.__anext__()
    assert first == b"\x00\xff"
    stream.close()
    assert reader.cancelled
    assert abort_ctor.instances[-1].aborted
    with pytest.raises(StopAsyncIteration):
        await stream.__anext__()


@pytest.mark.asyncio
async def test_browser_websocket_port_binary_type_and_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    listeners: dict[str, Any] = {}
    sent: list[Any] = []

    class _FakeNativeWs:
        def __init__(self, url: str) -> None:
            self.url = url
            self.binaryType = "blob"

        def addEventListener(self, name: str, cb: Any) -> None:
            listeners[name] = cb

        def removeEventListener(self, name: str, cb: Any) -> None:
            listeners.pop(name, None)

        def send(self, payload: Any) -> None:
            sent.append(payload)

        def close(self) -> None:
            pass

    fake_browser = SimpleNamespace(
        WebSocket=SimpleNamespace(new=lambda url, *_a: _FakeNativeWs(url)),
        Uint8Array=_FakeUint8ArrayCtor,
        pyodide=SimpleNamespace(ffi=SimpleNamespace(create_proxy=lambda fn: fn, to_js=lambda v: v)),
    )
    monkeypatch.setattr(browser_ws_mod, "ENVIRONMENT", "browser-main")
    monkeypatch.setattr(browser_ws_mod, "IS_EMSCRIPTEN", True)
    monkeypatch.setattr(browser_ws_mod, "IS_WORKER", False)
    monkeypatch.setattr(browser_ws_mod, "_raw_browser", fake_browser)

    port = browser_ws_mod.BrowserWebSocketPort()
    received_bin: list[bytes] = []
    conn = port.open(
        "/ws",
        on_open=lambda: None,
        on_message=lambda _t: None,
        on_binary=lambda data: received_bin.append(data),
        on_error=lambda: None,
        on_close=lambda _c, _r, _w: None,
    )
    assert cast("Any", conn)._ws.binaryType == "arraybuffer"
    listeners["message"](SimpleNamespace(data=b"\x00\xffWCPB"))
    assert received_bin == [b"\x00\xffWCPB"]
    conn.send(b"\x01\x02")
    assert sent == [b"\x01\x02"]
    conn.close()


@pytest.mark.asyncio
async def test_server_fetch_port_stream_bytes_and_hydration_exclusion() -> None:
    async def asgi_app(scope: dict[str, Any], receive: Any, send: Any) -> None:
        path = scope["path"]
        if path == "/json":
            body = b'{"ok":true}'
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"content-type", b"application/json")],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return
        if path == "/wcpb":
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"content-type", WCPB_FRAME_MEDIA_TYPE.encode("ascii"))],
                }
            )
            await send({"type": "http.response.body", "body": b"WCPB\x01\x00\xff"})
            return
        if path == "/bin-stream":
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"content-type", WCPB_STREAM_MEDIA_TYPE.encode("ascii"))],
                }
            )
            await send({"type": "http.response.body", "body": b"\x00\x01", "more_body": True})
            await send({"type": "http.response.body", "body": b"\xff\xfe", "more_body": False})
            return

    port = ServerFetchPort()
    port.configure(cast("Any", asgi_app))
    try:
        json_res = await port.fetch("/json")
        assert json_res.text == '{"ok":true}'

        bin_res = await port.fetch("/wcpb", method="POST", body=b"req")
        assert bin_res.content == b"WCPB\x01\x00\xff"
        assert bin_res.text == ""

        transfer = port.get_transfer_data()
        assert "/json" in transfer
        assert not any("/wcpb" in k for k in transfer)

        stream = await port.stream_bytes("/bin-stream", method="POST", body=b"req")
        chunks = [chunk async for chunk in stream]
        await stream.aclose()
        assert b"".join(chunks) == b"\x00\x01\xff\xfe"
    finally:
        with contextlib.suppress(Exception):
            await port.close()


@pytest.mark.asyncio
async def test_fetch_middleware_wraps_stream_bytes_and_fake_ports() -> None:
    fake = FakeFetchPort(
        responses={
            ("GET", "/canned"): Response(
                text="", content=b"\x89PNG", headers={}, status_code=200, status_text="OK", ok=True
            )
        },
        byte_streams={("POST", "/stream"): [b"WCP", b"B"]},
    )
    registry = FetchMiddlewareRegistry()

    async def auth_mw(req: FetchRequest, nxt: Any) -> Any:
        req.headers = {**(req.headers or {}), "Authorization": "Bearer tok"}
        return await nxt(req)

    registry.use(auth_mw)
    wrapped = _MiddlewareFetchPort(fake, registry)

    stream = await wrapped.stream_bytes("/stream", method="POST", body=b"abc")
    assert [c async for c in stream] == [b"WCP", b"B"]
    assert fake.requests[-1].headers["Authorization"] == "Bearer tok"

    canned = await wrapped.stream_bytes("/canned")
    assert [c async for c in canned] == [b"\x89PNG"]

    canned_abort = await fake.stream_bytes("/stream", method="POST")
    canned_abort.close()
    assert ("POST", "/stream") in fake.aborted_streams

    with pytest.raises(KeyError):
        await fake.stream_bytes("/missing")

    ws_port = FakeWebSocketPort()
    got_bin: list[bytes] = []
    conn = ws_port.open("/ws", on_message=lambda _t: None, on_binary=lambda data: got_bin.append(data))
    ws_port.emit_binary("/ws", b"\x00WCPB")
    assert got_bin == [b"\x00WCPB"]
    conn.send("hi")
    conn.send(b"\x01\x02")
    assert ws_port.sent_frames("/ws") == ["hi", b"\x01\x02"]


@pytest.mark.asyncio
async def test_server_byte_fetch_stream_sync_close_releases_and_stops_pending_anext() -> None:
    import asyncio
    from collections.abc import AsyncIterator

    from webcompy_server.ports._fetch import _ServerByteFetchStream

    released = asyncio.Event()
    gate = asyncio.Event()

    class _FakeCM:
        async def __aexit__(self, *_args: Any) -> None:
            released.set()

    class _FakeResponse:
        async def aiter_bytes(self) -> AsyncIterator[bytes]:
            yield b"first"
            await gate.wait()
            yield b"never"

    stream = _ServerByteFetchStream(200, {}, True, _FakeCM(), cast("Any", _FakeResponse()))
    assert await stream.__anext__() == b"first"

    pending = asyncio.create_task(stream.__anext__())
    await asyncio.sleep(0)
    stream.close()

    with pytest.raises(StopAsyncIteration):
        await asyncio.wait_for(pending, timeout=1.0)
    await asyncio.sleep(0)
    assert released.is_set()

    async def blocking_asgi(scope: dict[str, Any], receive: Any, send: Any) -> None:
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", WCPB_STREAM_MEDIA_TYPE.encode("ascii"))],
            }
        )
        await send({"type": "http.response.body", "body": b"\x01\x02", "more_body": True})
        await send({"type": "http.response.body", "body": b"\x03\x04", "more_body": False})

    port = ServerFetchPort()
    port.configure(cast("Any", blocking_asgi))
    try:
        byte_stream = await port.stream_bytes("/s", method="POST", body=b"req")
        byte_stream.close()
        with pytest.raises(StopAsyncIteration):
            await byte_stream.__anext__()
    finally:
        await port.close()


def test_fake_websocket_port_emit_binary_legacy_positional_protocols() -> None:
    from webcompy_testing import FakeWebSocketPort

    ws_port = FakeWebSocketPort()
    got_v1: list[bytes] = []
    got_v2: list[bytes] = []
    ws_port.open(
        "/ws",
        protocols=("v1",),
        on_open=lambda: None,
        on_message=lambda _t: None,
        on_binary=got_v1.append,
        on_error=lambda: None,
        on_close=lambda _c, _r, _w: None,
    )
    ws_port.open(
        "/ws",
        protocols=("v2",),
        on_open=lambda: None,
        on_message=lambda _t: None,
        on_binary=got_v2.append,
        on_error=lambda: None,
        on_close=lambda _c, _r, _w: None,
    )

    ws_port.emit_binary("/ws", cast("Any", ("v1",)))
    assert got_v1 == [b""]
    assert got_v2 == []

    ws_port.emit_binary("/ws", b"\x01\x02", protocols=("v2",))
    assert got_v2 == [b"\x01\x02"]


@pytest.mark.asyncio
async def test_textual_media_types_preserve_response_text_and_transfer_eligibility() -> None:
    from webcompy.ports._fetch import _is_textual_media_type

    for ct in (
        "application/x-ndjson; charset=utf-8",
        "application/ndjson",
        "application/jsonl",
        "application/yaml",
        "application/x-yaml",
        "application/toml",
        "application/graphql",
        "application/ecmascript",
        "application/vnd.custom+yaml",
        "text/plain",
    ):
        assert _is_textual_media_type(ct) is True

    for ct in (
        "application/octet-stream",
        WCPB_FRAME_MEDIA_TYPE,
        WCPB_STREAM_MEDIA_TYPE,
        "image/png",
        "application/pdf",
    ):
        assert _is_textual_media_type(ct) is False

    async def app(scope: dict[str, Any], receive: Any, send: Any) -> None:
        path = scope["path"]
        if path == "/events.ndjson":
            ct = b"application/x-ndjson"
            body = b'{"a":1}\n{"a":2}\n'
        elif path == "/config.yaml":
            ct = b"application/yaml"
            body = b"key: value\n"
        else:
            ct = b"application/octet-stream"
            body = b"\x00\xff\xfe"
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", ct)]})
        await send({"type": "http.response.body", "body": body})

    port = ServerFetchPort()
    port.configure(cast("Any", app))
    try:
        ndjson_res = await port.fetch("/events.ndjson")
        yaml_res = await port.fetch("/config.yaml")
        bin_res = await port.fetch("/blob.bin")

        assert ndjson_res.text == '{"a":1}\n{"a":2}\n'
        assert yaml_res.text == "key: value\n"
        assert bin_res.text == ""
        assert bin_res.content == b"\x00\xff\xfe"

        transfer = port.get_transfer_data()
        assert "/events.ndjson" in transfer
        assert "/config.yaml" in transfer
        assert "/blob.bin" not in transfer
    finally:
        await port.close()


@pytest.mark.asyncio
async def test_server_fetch_cache_isolates_accept_headers_under_content_negotiation() -> None:
    calls: list[str] = []

    async def negotiated_app(scope: dict[str, Any], receive: Any, send: Any) -> None:
        accept = ""
        for k, v in scope.get("headers") or ():
            if k.lower() == b"accept":
                accept = v.decode("latin-1")
        calls.append(accept)
        if WCPB_FRAME_MEDIA_TYPE in accept:
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [(b"content-type", WCPB_FRAME_MEDIA_TYPE.encode("latin-1"))],
                }
            )
            await send({"type": "http.response.body", "body": b"\x89WCPB"})
            return
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": b'{"format":"json"}'})

    port_a = ServerFetchPort()
    port_a.configure(cast("Any", negotiated_app))
    try:
        r_wcpb = await port_a.fetch(
            "/rpc",
            method="POST",
            headers={"Accept": f"{WCPB_FRAME_MEDIA_TYPE}, application/json"},
            body='{"id":1}',
        )
        r_json = await port_a.fetch(
            "/rpc",
            method="POST",
            headers={"Accept": "application/json"},
            body='{"id":1}',
        )
        assert r_wcpb.content == b"\x89WCPB"
        assert r_wcpb.text == ""
        assert r_json.text == '{"format":"json"}'
        assert len(calls) == 2

        await port_a.fetch(
            "/rpc",
            method="POST",
            headers={"Accept": "application/json"},
            body='{"id":1}',
        )
        assert len(calls) == 2

        transfer = port_a.get_transfer_data()
        assert transfer == {
            'POST:/rpc:{"id":1}': transfer['POST:/rpc:{"id":1}'],
        }
        assert transfer['POST:/rpc:{"id":1}'].body == '{"format":"json"}'
    finally:
        await port_a.close()

    calls.clear()
    port_b = ServerFetchPort()
    port_b.configure(cast("Any", negotiated_app))
    try:
        r_json_first = await port_b.fetch(
            "/rpc",
            method="POST",
            headers={"Accept": "application/json"},
            body='{"id":2}',
        )
        r_wcpb_second = await port_b.fetch(
            "/rpc",
            method="POST",
            headers={"Accept": f"{WCPB_FRAME_MEDIA_TYPE}, application/json"},
            body='{"id":2}',
        )
        assert r_json_first.text == '{"format":"json"}'
        assert r_wcpb_second.content == b"\x89WCPB"
        assert len(calls) == 2
        port_b.clear_cache()
        assert port_b._accept_cache == {}
    finally:
        await port_b.close()


@pytest.mark.asyncio
async def test_server_byte_fetch_stream_avoids_bare_task_scheduling_and_routes_via_scheduler_port() -> None:
    import ast
    import asyncio
    from collections.abc import AsyncIterator
    from pathlib import Path

    from webcompy.di._scope import DIScope, _active_di_scope
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy_server.ports._async_scheduler import ServerAsyncSchedulerPort
    from webcompy_server.ports._fetch import _ServerByteFetchStream

    source_path = (
        Path(__file__).resolve().parent.parent.parent
        / "packages"
        / "webcompy-server"
        / "src"
        / "webcompy_server"
        / "ports"
        / "_fetch.py"
    )
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            assert node.attr not in {"create_task", "ensure_future"}

    released = asyncio.Event()

    class _FakeCM:
        async def __aexit__(self, *_args: Any) -> None:
            released.set()

    class _FakeResponse:
        async def aiter_bytes(self) -> AsyncIterator[bytes]:
            yield b"chunk"

    scheduler = ServerAsyncSchedulerPort()
    scope = DIScope()
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
    token = _active_di_scope.set(scope)
    try:
        stream = _ServerByteFetchStream(200, {}, True, _FakeCM(), cast("Any", _FakeResponse()))
        stream.close()
        assert not released.is_set()
        await scheduler.await_pending()
        assert released.is_set()
    finally:
        _active_di_scope.reset(token)
        scope.dispose()
