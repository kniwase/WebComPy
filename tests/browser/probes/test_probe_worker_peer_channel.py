"""Non-COI direct worker-to-worker MessageChannel P2P transfer probe contracts.

Verifies on the pinned PyScript runtime (without Cross-Origin Isolation) that two
``PyWorker`` instances receive transferred ``MessageChannel`` ports via per-worker
control ports, exchange bidirectional zero-copy ``ArrayBuffer`` payloads directly
peer-to-peer (detaching the sender buffer with ``byteLength == 0``), route zero
payload frames through the main control ports after handoff, and tear down cleanly.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from typing import Any


def _build_worker_config(js_mod: Any) -> dict[str, Any]:
    py_script = js_mod.document.querySelector('script[type="py"][config]')
    raw_cfg = json.loads(py_script.getAttribute("config"))
    origin = str(js_mod.location.origin).rstrip("/")

    def _abs_url(url: str) -> str:
        return f"{origin}{url}" if url.startswith("/") else url

    return {
        "sync_main_only": True,
        "experimental_create_proxy": "auto",
        "interpreter": _abs_url(raw_cfg["interpreter"]),
        "lockFileURL": _abs_url(raw_cfg["lockFileURL"]),
    }


async def test_probe_worker_peer_message_channel_non_coi_zero_copy(app: Any) -> None:
    import js
    from pyodide.ffi import to_js
    from pyscript import PyWorker, ffi

    assert not bool(getattr(js, "crossOriginIsolated", False)), (
        "Expected non-COI test harness environment (crossOriginIsolated == False)"
    )

    worker_a_src = """
import json
import js
from polyscript import xworker
from pyodide.ffi import create_proxy, to_js

_proxies = []
_ctrl_port = None
_p2p_port = None
_sender_detached = False

def _send_ctrl(payload):
    _ctrl_port.postMessage(json.dumps(payload))

def _on_p2p_message(event):
    data = event.data
    kind = str(getattr(data, "kind", ""))
    if kind != "pong":
        return
    received = [int(v) for v in js.Uint8Array.new(data.buf)]
    try:
        _p2p_port.onmessage = None
        _p2p_port.close()
    except Exception:
        pass
    _send_ctrl({
        "type": "a_done",
        "sender_detached": _sender_detached,
        "pong_bytes": received,
    })

def _on_ctrl_message(event):
    global _p2p_port, _sender_detached
    data = event.data
    if str(getattr(data, "type", "")) != "wc_peer_attach":
        return
    port = event.ports[0]
    _p2p_port = port
    p2p_cb = create_proxy(_on_p2p_message)
    _proxies.append(p2p_cb)
    port.onmessage = p2p_cb
    port.start()

    src_u8 = js.Uint8Array.new([10, 20, 30, 40, 50, 60])
    ab = src_u8.buffer
    assert int(ab.byteLength) == 6
    msg = to_js({"kind": "ping", "buf": ab}, dict_converter=js.Object.fromEntries)
    port.postMessage(msg, to_js([ab]))
    _sender_detached = int(ab.byteLength) == 0

def _on_init(event):
    global _ctrl_port
    data = event.data
    if str(getattr(data, "type", "")) != "wc_init":
        return
    if not event.ports or int(event.ports.length) < 1:
        return
    _ctrl_port = event.ports[0]
    ctrl_cb = create_proxy(_on_ctrl_message)
    _proxies.append(ctrl_cb)
    _ctrl_port.onmessage = ctrl_cb
    _ctrl_port.start()
    _send_ctrl({"type": "ready"})

_init_cb = create_proxy(_on_init)
_proxies.append(_init_cb)
xworker.onmessage = _init_cb
"""

    worker_b_src = """
import json
import js
from polyscript import xworker
from pyodide.ffi import create_proxy, to_js

_proxies = []
_ctrl_port = None
_p2p_port = None

def _send_ctrl(payload):
    _ctrl_port.postMessage(json.dumps(payload))

def _on_p2p_message(event):
    data = event.data
    kind = str(getattr(data, "kind", ""))
    if kind != "ping":
        return
    incoming = [int(v) for v in js.Uint8Array.new(data.buf)]
    reply_u8 = js.Uint8Array.new(list(reversed(incoming)))
    reply_ab = reply_u8.buffer
    assert int(reply_ab.byteLength) == len(incoming)
    msg = to_js({"kind": "pong", "buf": reply_ab}, dict_converter=js.Object.fromEntries)
    _p2p_port.postMessage(msg, to_js([reply_ab]))
    reply_detached = int(reply_ab.byteLength) == 0
    try:
        _p2p_port.onmessage = None
        _p2p_port.close()
    except Exception:
        pass
    _send_ctrl({
        "type": "b_done",
        "ping_bytes": incoming,
        "reply_detached": reply_detached,
    })

def _on_ctrl_message(event):
    global _p2p_port
    data = event.data
    if str(getattr(data, "type", "")) != "wc_peer_attach":
        return
    port = event.ports[0]
    _p2p_port = port
    p2p_cb = create_proxy(_on_p2p_message)
    _proxies.append(p2p_cb)
    port.onmessage = p2p_cb
    port.start()

def _on_init(event):
    global _ctrl_port
    data = event.data
    if str(getattr(data, "type", "")) != "wc_init":
        return
    if not event.ports or int(event.ports.length) < 1:
        return
    _ctrl_port = event.ports[0]
    ctrl_cb = create_proxy(_on_ctrl_message)
    _proxies.append(ctrl_cb)
    _ctrl_port.onmessage = ctrl_cb
    _ctrl_port.start()
    _send_ctrl({"type": "ready"})

_init_cb = create_proxy(_on_init)
_proxies.append(_init_cb)
xworker.onmessage = _init_cb
"""

    worker_cfg = _build_worker_config(js)
    cfg_js = to_js(worker_cfg, dict_converter=js.Object.fromEntries)
    blob_a = js.Blob.new([worker_a_src], to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries))
    blob_b = js.Blob.new([worker_b_src], to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries))
    url_a = str(js.URL.createObjectURL(blob_a))
    url_b = str(js.URL.createObjectURL(blob_b))

    proxies: list[Any] = []
    worker_a: Any = None
    worker_b: Any = None
    ctrl_a = js.MessageChannel.new()
    ctrl_b = js.MessageChannel.new()
    try:
        worker_a = PyWorker(url_a, type="pyodide", config=cfg_js)
        worker_b = PyWorker(url_b, type="pyodide", config=cfg_js)

        loop = asyncio.get_running_loop()
        ready_a: asyncio.Future[None] = loop.create_future()
        ready_b: asyncio.Future[None] = loop.create_future()
        done_a: asyncio.Future[dict[str, Any]] = loop.create_future()
        done_b: asyncio.Future[dict[str, Any]] = loop.create_future()
        main_frames: list[dict[str, Any]] = []
        worker_errors: list[str] = []

        def _make_on_ctrl(
            tag: str,
            ready_fut: asyncio.Future[None],
            done_fut: asyncio.Future[dict[str, Any]],
        ) -> Any:
            def _handler(event: Any) -> None:
                raw = str(event.data)
                parsed = json.loads(raw)
                main_frames.append({"worker": tag, **parsed})
                msg_type = parsed.get("type")
                if msg_type == "ready" and not ready_fut.done():
                    ready_fut.set_result(None)
                elif msg_type in {"a_done", "b_done"} and not done_fut.done():
                    done_fut.set_result(parsed)

            proxy = ffi.create_proxy(_handler)
            proxies.append(proxy)
            return proxy

        def _make_on_err(tag: str) -> Any:
            def _err(event: Any) -> None:
                err = getattr(event, "error", None)
                worker_errors.append(f"{tag}:{err if err is not None else event}")

            proxy = ffi.create_proxy(_err)
            proxies.append(proxy)
            return proxy

        worker_a.onerror = _make_on_err("a")
        worker_b.onerror = _make_on_err("b")
        ctrl_a.port1.onmessage = _make_on_ctrl("a", ready_a, done_a)
        ctrl_b.port1.onmessage = _make_on_ctrl("b", ready_b, done_b)
        ctrl_a.port1.start()
        ctrl_b.port1.start()

        await asyncio.wait_for(worker_a.ready, timeout=30.0)
        await asyncio.wait_for(worker_b.ready, timeout=30.0)

        worker_a.postMessage(
            to_js({"type": "wc_init"}, dict_converter=js.Object.fromEntries),
            to_js([ctrl_a.port2]),
        )
        worker_b.postMessage(
            to_js({"type": "wc_init"}, dict_converter=js.Object.fromEntries),
            to_js([ctrl_b.port2]),
        )
        await asyncio.wait_for(asyncio.gather(ready_a, ready_b), timeout=30.0)

        p2p = js.MessageChannel.new()
        ctrl_b.port1.postMessage(
            to_js({"type": "wc_peer_attach"}, dict_converter=js.Object.fromEntries),
            to_js([p2p.port2]),
        )
        ctrl_a.port1.postMessage(
            to_js({"type": "wc_peer_attach"}, dict_converter=js.Object.fromEntries),
            to_js([p2p.port1]),
        )

        res_a, res_b = await asyncio.wait_for(asyncio.gather(done_a, done_b), timeout=30.0)
        assert worker_errors == []
        assert res_a["sender_detached"] is True
        assert res_a["pong_bytes"] == [60, 50, 40, 30, 20, 10]
        assert res_b["ping_bytes"] == [10, 20, 30, 40, 50, 60]
        assert res_b["reply_detached"] is True

        main_types = {frame.get("type") for frame in main_frames}
        assert main_types == {"ready", "a_done", "b_done"}
        assert not any(frame.get("kind") in {"ping", "pong"} for frame in main_frames)
    finally:
        for port in (ctrl_a.port1, ctrl_b.port1):
            with contextlib.suppress(Exception):
                port.onmessage = None
                port.close()
        for w in (worker_a, worker_b):
            if w is not None:
                with contextlib.suppress(Exception):
                    w.onerror = None
                    w.terminate()
        for proxy in proxies:
            with contextlib.suppress(Exception):
                proxy.destroy()
        for blob_url in (url_a, url_b):
            with contextlib.suppress(Exception):
                js.URL.revokeObjectURL(blob_url)
