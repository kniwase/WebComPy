"""Non-COI direct worker-to-worker MessageChannel P2P transfer probe contracts.

Verifies on the pinned Pyodide runtime (without Cross-Origin Isolation) that two
workers spawned via ``WorkerHost`` receive transferred ``MessageChannel`` ports
via per-worker control ports, exchange bidirectional zero-copy ``ArrayBuffer``
payloads directly peer-to-peer (detaching the sender buffer with
``byteLength == 0``), route zero payload frames through the main control ports
after handoff, and tear down cleanly.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from typing import Any


def _build_worker_pyodide_config(js_mod: Any) -> dict[str, Any]:
    manifest_el = js_mod.document.getElementById("wc-manifest")
    manifest = json.loads(manifest_el.textContent)
    raw_cfg = manifest.get("pyodide", {})
    origin = str(js_mod.location.origin).rstrip("/")

    def _abs_url(url: str) -> str:
        return f"{origin}{url}" if url.startswith("/") else url

    cfg: dict[str, Any] = {
        "index_url": _abs_url(raw_cfg["index_url"]),
    }
    if raw_cfg.get("lockfile_url"):
        cfg["lockfile_url"] = _abs_url(raw_cfg["lockfile_url"])
    return cfg


async def test_probe_worker_peer_message_channel_non_coi_zero_copy(app: Any) -> None:
    import js
    from pyodide.ffi import create_proxy, to_js

    assert not bool(getattr(js, "crossOriginIsolated", False)), (
        "Expected non-COI test harness environment (crossOriginIsolated == False)"
    )

    worker_a_src = """
import json
import js
from pyodide.ffi import create_proxy, to_js

_proxies = []
_ctrl_port = js.__webcompy_worker_host__.controlPort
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

ctrl_cb = create_proxy(_on_ctrl_message)
_proxies.append(ctrl_cb)
_ctrl_port.onmessage = ctrl_cb
_ctrl_port.start()
_ctrl_port.postMessage(to_js({"type": "__webcompy_ready__"}, dict_converter=js.Object.fromEntries))
"""

    worker_b_src = """
import json
import js
from pyodide.ffi import create_proxy, to_js

_proxies = []
_ctrl_port = js.__webcompy_worker_host__.controlPort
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

ctrl_cb = create_proxy(_on_ctrl_message)
_proxies.append(ctrl_cb)
_ctrl_port.onmessage = ctrl_cb
_ctrl_port.start()
_ctrl_port.postMessage(to_js({"type": "__webcompy_ready__"}, dict_converter=js.Object.fromEntries))
"""

    worker_host = js.globalThis.__webcompy_host__.workerHost
    worker_cfg = _build_worker_pyodide_config(js)
    blob_a = js.Blob.new([worker_a_src], to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries))
    blob_b = js.Blob.new([worker_b_src], to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries))
    url_a = str(js.URL.createObjectURL(blob_a))
    url_b = str(js.URL.createObjectURL(blob_b))

    proxies: list[Any] = []
    handle_a: Any = None
    handle_b: Any = None
    try:
        handle_a, handle_b = await asyncio.wait_for(
            asyncio.gather(
                worker_host.spawn(
                    to_js(
                        {"name": "peer-probe-a", "role": "compute", "script_url": url_a, "pyodide": worker_cfg},
                        dict_converter=js.Object.fromEntries,
                    )
                ),
                worker_host.spawn(
                    to_js(
                        {"name": "peer-probe-b", "role": "compute", "script_url": url_b, "pyodide": worker_cfg},
                        dict_converter=js.Object.fromEntries,
                    )
                ),
            ),
            timeout=30.0,
        )

        loop = asyncio.get_running_loop()
        done_a: asyncio.Future[dict[str, Any]] = loop.create_future()
        done_b: asyncio.Future[dict[str, Any]] = loop.create_future()
        main_frames: list[dict[str, Any]] = []
        worker_errors: list[str] = []

        def _make_on_ctrl(tag: str, done_fut: asyncio.Future[dict[str, Any]]) -> Any:
            def _handler(event: Any) -> None:
                raw = event.data
                if not isinstance(raw, str):
                    return
                parsed = json.loads(raw)
                main_frames.append({"worker": tag, **parsed})
                if parsed.get("type") in {"a_done", "b_done"} and not done_fut.done():
                    done_fut.set_result(parsed)

            proxy = create_proxy(_handler)
            proxies.append(proxy)
            return proxy

        def _make_on_err(tag: str) -> Any:
            def _err(event: Any) -> None:
                err = getattr(event, "error", None)
                worker_errors.append(f"{tag}:{err if err is not None else event}")

            proxy = create_proxy(_err)
            proxies.append(proxy)
            return proxy

        handle_a.worker.onerror = _make_on_err("a")
        handle_b.worker.onerror = _make_on_err("b")
        handle_a.port.onmessage = _make_on_ctrl("a", done_a)
        handle_b.port.onmessage = _make_on_ctrl("b", done_b)
        handle_a.port.start()
        handle_b.port.start()

        p2p = js.MessageChannel.new()
        handle_b.port.postMessage(
            to_js({"type": "wc_peer_attach"}, dict_converter=js.Object.fromEntries),
            to_js([p2p.port2]),
        )
        handle_a.port.postMessage(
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
        assert main_types == {"a_done", "b_done"}
        assert not any(frame.get("kind") in {"ping", "pong"} for frame in main_frames)
    finally:
        for h in (handle_a, handle_b):
            if h is not None:
                with contextlib.suppress(Exception):
                    h.port.onmessage = None
                    h.port.close()
                with contextlib.suppress(Exception):
                    h.worker.onerror = None
                    h.terminate()
        for proxy in proxies:
            with contextlib.suppress(Exception):
                proxy.destroy()
        for blob_url in (url_a, url_b):
            with contextlib.suppress(Exception):
                js.URL.revokeObjectURL(blob_url)
