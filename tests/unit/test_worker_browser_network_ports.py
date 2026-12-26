"""Unit tests for worker-global Web API resolution in browser network ports."""

from __future__ import annotations

import inspect
import sys
from types import ModuleType, SimpleNamespace
from typing import Any, ClassVar, cast

import pytest

from webcompy.exception import WebComPyException
from webcompy.ports._browser import _event_source as es_mod
from webcompy.ports._browser import _fetch as fetch_mod
from webcompy.ports._browser import _websocket as ws_mod
from webcompy.ports._browser._globals import (
    _normalize_worker_base,
    _resolve_web_globals,
    _resolve_worker_url,
)


class _FakeUint8Array:
    def __init__(self, data: bytes) -> None:
        self._data = data

    @classmethod
    def new(cls, buf: Any) -> _FakeUint8Array:
        if isinstance(buf, (bytes, bytearray)):
            return cls(bytes(buf))
        if isinstance(buf, _FakeArrayBuffer):
            return cls(buf.raw)
        return cls(b"")

    def to_bytes(self) -> bytes:
        return self._data


class _FakeArrayBuffer:
    def __init__(self, raw: bytes) -> None:
        self.raw = raw


class _FakeHeaders:
    def __init__(self, entries: list[tuple[str, str]] | None = None) -> None:
        self._entries = dict(entries or [])

    @classmethod
    def new(cls, raw: Any = None) -> _FakeHeaders:
        if raw is None:
            return cls([])
        if isinstance(raw, dict):
            return cls([(str(k), str(v)) for k, v in raw.items()])
        return cls([(str(k), str(v)) for k, v in raw])

    def set(self, key: str, value: str) -> None:
        self._entries[key] = value

    def keys(self) -> list[str]:
        return list(self._entries.keys())

    def values(self) -> list[str]:
        return list(self._entries.values())

    def entries(self) -> list[tuple[str, str]]:
        return list(self._entries.items())


class _FakeAbortController:
    def __init__(self) -> None:
        self.signal = SimpleNamespace(aborted=False)
        self.aborted = False

    @classmethod
    def new(cls) -> _FakeAbortController:
        return cls()

    def abort(self) -> None:
        self.aborted = True
        self.signal.aborted = True


class _FakeTextDecoder:
    @classmethod
    def new(cls, *_args: Any) -> _FakeTextDecoder:
        return cls()

    def decode(self, chunk: Any = None, *_args: Any, **_kwargs: Any) -> str:
        if chunk is None:
            return ""
        if isinstance(chunk, (bytes, bytearray)):
            return bytes(chunk).decode("utf-8", errors="replace")
        return str(chunk)


class _FakeWebSocket:
    instances: ClassVar[list[_FakeWebSocket]] = []

    def __init__(self, url: str, protocols: Any = None) -> None:
        self.url = url
        self.protocols = protocols
        self.readyState = 1
        self.listeners: dict[str, list[Any]] = {}
        self.sent: list[Any] = []
        self.closed_args: tuple[int, str] | None = None
        _FakeWebSocket.instances.append(self)

    @classmethod
    def new(cls, url: str, protocols: Any = None) -> _FakeWebSocket:
        return cls(url, protocols)

    def addEventListener(self, event_type: str, listener: Any) -> None:
        self.listeners.setdefault(event_type, []).append(listener)

    def removeEventListener(self, event_type: str, listener: Any) -> None:
        if event_type in self.listeners:
            self.listeners[event_type] = [fn for fn in self.listeners[event_type] if fn is not listener]

    def send(self, data: Any) -> None:
        self.sent.append(data)

    def close(self, code: int = 1000, reason: str = "") -> None:
        self.readyState = 3
        self.closed_args = (code, reason)
        for fn in list(self.listeners.get("close", ())):
            fn(SimpleNamespace(code=code, reason=reason, wasClean=True))


class _FakeEventSource:
    instances: ClassVar[list[_FakeEventSource]] = []

    def __init__(self, url: str) -> None:
        self.url = url
        self.readyState = 1
        self.onopen: Any = None
        self.onerror: Any = None
        self.listeners: dict[str, list[Any]] = {}
        self.closed = False
        _FakeEventSource.instances.append(self)

    @classmethod
    def new(cls, url: str) -> _FakeEventSource:
        return cls(url)

    def addEventListener(self, event_type: str, listener: Any) -> None:
        self.listeners.setdefault(event_type, []).append(listener)

    def removeEventListener(self, event_type: str, listener: Any) -> None:
        if event_type in self.listeners:
            self.listeners[event_type] = [fn for fn in self.listeners[event_type] if fn is not listener]

    def close(self) -> None:
        self.readyState = 2
        self.closed = True


def _install_fake_worker_runtime(monkeypatch: pytest.MonkeyPatch) -> tuple[ModuleType, list[tuple[str, Any]]]:
    jsnull = object()
    undefined = object()
    fetch_calls: list[tuple[str, Any]] = []

    async def _fake_fetch(
        url: str,
        *,
        method: str = "GET",
        headers: Any = None,
        body: Any = None,
        signal: Any = None,
    ) -> Any:
        fetch_calls.append((url, {"method": method, "headers": headers, "body": body, "signal": signal}))
        payload = b'{"worker":true}'

        async def _text() -> str:
            return payload.decode("utf-8")

        async def _array_buffer() -> bytes:
            return payload

        def _clone() -> Any:
            return SimpleNamespace(arrayBuffer=_array_buffer)

        chunks = [b"hello ", b"stream"]

        async def _read() -> Any:
            if chunks:
                return SimpleNamespace(done=False, value=chunks.pop(0))
            return SimpleNamespace(done=True, value=None)

        return SimpleNamespace(
            ok=True,
            status=200,
            statusText="OK",
            headers=_FakeHeaders([("content-type", "application/json")]),
            url=url,
            body=SimpleNamespace(getReader=lambda: SimpleNamespace(read=_read)),
            text=_text,
            clone=_clone,
            arrayBuffer=_array_buffer,
        )

    js_mod = ModuleType("js")
    cast("Any", js_mod).fetch = _fake_fetch  # type: ignore[attr-defined]
    cast("Any", js_mod).Headers = _FakeHeaders  # type: ignore[attr-defined]
    cast("Any", js_mod).AbortController = _FakeAbortController  # type: ignore[attr-defined]
    cast("Any", js_mod).TextDecoder = _FakeTextDecoder  # type: ignore[attr-defined]
    cast("Any", js_mod).WebSocket = _FakeWebSocket  # type: ignore[attr-defined]
    cast("Any", js_mod).EventSource = _FakeEventSource  # type: ignore[attr-defined]
    cast("Any", js_mod).Uint8Array = _FakeUint8Array  # type: ignore[attr-defined]
    cast("Any", js_mod).Object = SimpleNamespace(fromEntries=lambda v: dict(v))  # type: ignore[attr-defined]
    cast("Any", js_mod).undefined = undefined  # type: ignore[attr-defined]

    def _to_js(value: Any, dict_converter: Any = None, **_kwargs: Any) -> Any:
        if dict_converter is not None and isinstance(value, dict):
            return dict_converter(value)
        return value

    class _Proxy:
        def __init__(self, fn: Any) -> None:
            self._fn = fn
            self.destroyed = False

        def __call__(self, *args: Any, **kwargs: Any) -> Any:
            return self._fn(*args, **kwargs)

        def destroy(self) -> None:
            self.destroyed = True

    pyodide_mod = ModuleType("pyodide")
    pyodide_ffi_mod = ModuleType("pyodide.ffi")
    cast("Any", pyodide_ffi_mod).create_proxy = _Proxy  # type: ignore[attr-defined]
    cast("Any", pyodide_ffi_mod).to_js = _to_js  # type: ignore[attr-defined]
    cast("Any", pyodide_ffi_mod).jsnull = jsnull  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "js", js_mod)
    monkeypatch.setitem(sys.modules, "pyodide", pyodide_mod)
    monkeypatch.setitem(sys.modules, "pyodide.ffi", pyodide_ffi_mod)
    monkeypatch.delitem(sys.modules, "pyscript", raising=False)
    return js_mod, fetch_calls


def test_resolve_web_globals_handles_main_worker_and_cpython(monkeypatch: pytest.MonkeyPatch) -> None:
    sentinel = object()
    assert (
        _resolve_web_globals(
            "TestPort",
            environment="browser-main",
            is_emscripten=True,
            is_worker=False,
            raw_browser=sentinel,
        )
        is sentinel
    )

    with pytest.raises(WebComPyException):
        _resolve_web_globals(
            "TestPort",
            environment="browser-main",
            is_emscripten=True,
            is_worker=False,
            raw_browser=None,
        )

    with pytest.raises(WebComPyException):
        _resolve_web_globals(
            "TestPort",
            environment="other",
            is_emscripten=True,
            is_worker=False,
            raw_browser=None,
        )

    js_mod, _ = _install_fake_worker_runtime(monkeypatch)
    resolved = _resolve_web_globals(
        "TestPort",
        environment="other",
        is_emscripten=True,
        is_worker=True,
        raw_browser=None,
    )
    assert not hasattr(resolved, "window")
    assert resolved.WebSocket is _FakeWebSocket
    assert resolved.EventSource is _FakeEventSource
    assert resolved.pyodide.ffi.is_none(None)
    assert resolved.pyodide.ffi.is_none(sys.modules["pyodide.ffi"].jsnull)
    assert resolved.pyodide.ffi.is_none(cast("Any", js_mod).undefined)
    assert not resolved.pyodide.ffi.is_none("value")


@pytest.mark.asyncio
async def test_browser_network_ports_succeed_inside_emscripten_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeWebSocket.instances.clear()
    _FakeEventSource.instances.clear()
    _, fetch_calls = _install_fake_worker_runtime(monkeypatch)

    for mod in (fetch_mod, ws_mod, es_mod):
        monkeypatch.setattr(mod, "ENVIRONMENT", "browser-worker")
        monkeypatch.setattr(mod, "IS_EMSCRIPTEN", True)
        monkeypatch.setattr(mod, "IS_WORKER", True)
        monkeypatch.setattr(mod, "_raw_browser", None)

    fetch_port = fetch_mod.BrowserFetchPort()
    response = await fetch_port.fetch("https://example.com/worker-data")
    assert response.ok is True
    assert response.status_code == 200
    assert response.json() == {"worker": True}
    assert fetch_calls[0][0] == "https://example.com/worker-data"

    stream = await fetch_port.stream("https://example.com/worker-stream", headers={"X-Worker": "1"})
    stream_chunks = [chunk async for chunk in stream]
    assert stream_chunks == ["hello ", "stream"]
    stream.close()
    assert fetch_calls[1][1]["headers"].entries() == [("X-Worker", "1")]

    ws_events: list[str] = []
    ws_port = ws_mod.BrowserWebSocketPort()
    conn = ws_port.open(
        "wss://example.com/ws",
        protocols=("chat",),
        on_open=lambda: ws_events.append("open"),
        on_message=lambda msg: ws_events.append(f"msg:{msg}"),
        on_binary=lambda: ws_events.append("bin"),
        on_error=lambda: ws_events.append("err"),
        on_close=lambda code, reason, clean: ws_events.append(f"close:{code}:{clean}"),
    )
    ws = _FakeWebSocket.instances[-1]
    ws.listeners["open"][0](None)
    ws.listeners["message"][0](SimpleNamespace(data="hello-worker"))
    conn.send("reply")
    assert ws.sent == ["reply"]
    ws.listeners["close"][0](SimpleNamespace(code=1000, reason="done", wasClean=True))
    conn.close()
    assert ws.closed_args == (1000, "")
    assert ws_events == ["open", "msg:hello-worker", "close:1000:True"]

    sse_events: list[tuple[str, str, str]] = []
    es_port = es_mod.BrowserEventSourcePort()
    cleanup = es_port.open(
        "https://example.com/events",
        events=("update",),
        on_open=lambda: sse_events.append(("open", "", "")),
        on_message=lambda ev, data, eid: sse_events.append((ev, data, eid)),
        on_error=lambda: sse_events.append(("error", "", "")),
        on_close=lambda: sse_events.append(("close", "", "")),
    )
    es = _FakeEventSource.instances[-1]
    es.listeners["open"][0](None)
    es.listeners["update"][0](SimpleNamespace(type="update", data="tick", lastEventId="42"))
    cleanup()
    assert es.closed is True
    assert sse_events == [("open", "", ""), ("update", "tick", "42"), ("close", "", "")]


def test_browser_network_ports_still_reject_non_worker_and_worker_missing_ctor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for mod, cls in (
        (fetch_mod, fetch_mod.BrowserFetchPort),
        (ws_mod, ws_mod.BrowserWebSocketPort),
        (es_mod, es_mod.BrowserEventSourcePort),
    ):
        monkeypatch.setattr(mod, "ENVIRONMENT", "browser-worker")
        monkeypatch.setattr(mod, "IS_EMSCRIPTEN", True)
        monkeypatch.setattr(mod, "IS_WORKER", False)
        with pytest.raises(WebComPyException):
            cls()

        monkeypatch.setattr(mod, "IS_EMSCRIPTEN", False)
        monkeypatch.setattr(mod, "IS_WORKER", True)
        with pytest.raises(WebComPyException):
            cls()

    js_mod, _ = _install_fake_worker_runtime(monkeypatch)
    monkeypatch.delattr(js_mod, "WebSocket")
    monkeypatch.delattr(js_mod, "EventSource")
    for mod in (ws_mod, es_mod):
        monkeypatch.setattr(mod, "ENVIRONMENT", "browser-worker")
        monkeypatch.setattr(mod, "IS_EMSCRIPTEN", True)
        monkeypatch.setattr(mod, "IS_WORKER", True)

    ws_port = ws_mod.BrowserWebSocketPort()
    with pytest.raises(WebComPyException):
        ws_port.open(
            "wss://example.com/ws",
            on_open=lambda: None,
            on_message=lambda _m: None,
            on_binary=lambda: None,
            on_error=lambda: None,
            on_close=lambda _c, _r, _w: None,
        )

    es_port = es_mod.BrowserEventSourcePort()
    with pytest.raises(WebComPyException):
        es_port.open(
            "https://example.com/sse",
            events=("message",),
            on_open=lambda: None,
            on_message=lambda _t, _d, _i: None,
            on_error=lambda: None,
            on_close=lambda: None,
        )
    assert inspect.iscoroutinefunction(fetch_mod.BrowserFetchPort.fetch)


def test_resolve_worker_url_handles_blob_location_fallbacks_and_schemes() -> None:
    assert _normalize_worker_base("") is None
    assert _normalize_worker_base("blob:https://example.test/uuid-123") == "https://example.test/uuid-123"
    assert _normalize_worker_base("file:///tmp/index.html") is None

    blob_browser = SimpleNamespace(
        location=SimpleNamespace(href="blob:http://127.0.0.1:8080/worker-uuid", origin="null"),
    )
    assert _resolve_worker_url(blob_browser, "https://cdn.example.test/app.json") == "https://cdn.example.test/app.json"
    assert (
        _resolve_worker_url(
            blob_browser,
            "/_webcompy-resource/documents/intro.md",
            base_href="https://app.example.test/docs/getting-started/",
        )
        == "https://app.example.test/_webcompy-resource/documents/intro.md"
    )
    assert (
        _resolve_worker_url(
            blob_browser,
            "assets/data.json",
            base_href="https://app.example.test/docs/getting-started/",
        )
        == "https://app.example.test/docs/getting-started/assets/data.json"
    )
    assert (
        _resolve_worker_url(
            blob_browser,
            "//cdn.example.test/lib.json",
            base_href="https://app.example.test/docs/",
        )
        == "https://cdn.example.test/lib.json"
    )
    assert (
        _resolve_worker_url(blob_browser, "/_webcompy-resource/x.md") == "http://127.0.0.1:8080/_webcompy-resource/x.md"
    )

    origin_only_browser = SimpleNamespace(
        location=SimpleNamespace(href="about:blank", origin="https://origin-only.test"),
    )
    assert _resolve_worker_url(origin_only_browser, "/ws/chat", websocket=True) == "wss://origin-only.test/ws/chat"
    assert (
        _resolve_worker_url(
            origin_only_browser,
            "/ws/chat",
            base_href="http://127.0.0.1:8080/app/",
            websocket=True,
        )
        == "ws://127.0.0.1:8080/ws/chat"
    )
    assert _resolve_worker_url(SimpleNamespace(location=None), "/relative") == "/relative"


@pytest.mark.asyncio
async def test_browser_network_ports_resolve_relative_urls_with_base_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _FakeWebSocket.instances.clear()
    _FakeEventSource.instances.clear()
    js_mod, fetch_calls = _install_fake_worker_runtime(monkeypatch)
    monkeypatch.setattr(js_mod, "location", SimpleNamespace(href="blob:http://127.0.0.1:9000/worker-id"), raising=False)

    for mod in (fetch_mod, ws_mod, es_mod):
        monkeypatch.setattr(mod, "ENVIRONMENT", "browser-worker")
        monkeypatch.setattr(mod, "IS_EMSCRIPTEN", True)
        monkeypatch.setattr(mod, "IS_WORKER", True)
        monkeypatch.setattr(mod, "_raw_browser", None)

    base = "https://docs.example.test/app/"
    fetch_port = fetch_mod.BrowserFetchPort(base_url=base)
    await fetch_port.fetch("/_webcompy-resource/guide.md")
    stream = await fetch_port.stream("relative/stream")
    stream.close()
    assert fetch_calls[0][0] == "https://docs.example.test/_webcompy-resource/guide.md"
    assert fetch_calls[1][0] == "https://docs.example.test/app/relative/stream"

    ws_port = ws_mod.BrowserWebSocketPort(base_url=base)
    conn = ws_port.open(
        "/api/ws",
        on_open=lambda: None,
        on_message=lambda _m: None,
        on_binary=lambda: None,
        on_error=lambda: None,
        on_close=lambda _c, _r, _w: None,
    )
    conn.close()
    assert _FakeWebSocket.instances[-1].url == "wss://docs.example.test/api/ws"

    es_port = es_mod.BrowserEventSourcePort(base_url=base)
    cleanup = es_port.open(
        "/api/sse",
        events=("ping",),
        on_open=lambda: None,
        on_message=lambda _e, _d, _i: None,
        on_error=lambda: None,
        on_close=lambda: None,
    )
    cleanup()
    assert _FakeEventSource.instances[-1].url == "https://docs.example.test/api/sse"
