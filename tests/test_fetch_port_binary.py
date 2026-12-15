"""Unit tests for binary network port extensions, middleware, and SSR exclusion."""

from __future__ import annotations

import contextlib
from types import SimpleNamespace
from typing import Any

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
        pyscript=SimpleNamespace(ffi=SimpleNamespace(to_js=lambda v: v)),
    )
    monkeypatch.setattr(browser_fetch_mod, "ENVIRONMENT", "pyscript")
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
        pyscript=SimpleNamespace(ffi=SimpleNamespace(create_proxy=lambda fn: fn, to_js=lambda v: v)),
    )
    monkeypatch.setattr(browser_ws_mod, "ENVIRONMENT", "pyscript")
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
    assert conn._ws.binaryType == "arraybuffer"  # type: ignore[attr-defined]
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
    port.configure(asgi_app)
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

    stream = _ServerByteFetchStream(200, {}, True, _FakeCM(), _FakeResponse())  # type: ignore[arg-type]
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
    port.configure(blocking_asgi)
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

    ws_port.emit_binary("/ws", ("v1",))  # type: ignore[arg-type]
    assert got_v1 == [b""]
    assert got_v2 == []

    ws_port.emit_binary("/ws", b"\x01\x02", protocols=("v2",))
    assert got_v2 == [b"\x01\x02"]
