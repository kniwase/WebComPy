"""Non-COI ``PyWorker`` + ``MessageChannel`` + ``Transferable`` + worker runtime contract.

Contracts codified as observed on the pinned PyScript runtime without
``COOP``/``COEP`` headers (``crossOriginIsolated`` is ``False``):

- A Pyodide ``PyWorker`` (``sync_main_only=True``, origin-prefixed runtime and
  package URLs for ``blob:`` scripts) boots cleanly and resolves
  ``await worker.ready`` without ``SharedArrayBuffer``.
- Handing over a ``MessageChannel`` ``port2`` via a tagged ``{"type": "wc_init"}``
  ``worker.postMessage`` handled by ``polyscript.xworker.onmessage`` establishes
  bidirectional messaging without triggering ``worker.onerror`` postbacks.
- ``Transferable`` ``ArrayBuffer`` transfer detaches the sender's buffer
  (``byteLength == 0``) and preserves exact byte contents on the receiver in both
  main-to-worker and worker-to-main directions.
- Inside the worker, ``import webcompy`` succeeds without touching ``window`` or
  ``document``, ``IS_WORKER is True``, ``ENVIRONMENT == "other"``, ``browser is None``,
  ``webcompy.logging`` emits cleanly via worker ``js.console``, and
  ``webcompy.aio._aio.aio_run`` schedules coroutines on the worker WebLoop.
- Calling ``worker.terminate()`` tears down the worker cleanly with zero console errors.
"""

from __future__ import annotations

import asyncio
import json

_WORKER_SCRIPT = """
import asyncio
import os
import sys

if os.path.isdir("/home/pyodide/_wc_src") and "/home/pyodide/_wc_src" not in sys.path:
    sys.path.insert(0, "/home/pyodide/_wc_src")

import js
import pyscript
from polyscript import xworker
from pyodide.ffi import create_proxy, to_js

_port = None
_proxies = []


def _send_to_main(payload, transfer=None):
    js_payload = to_js(payload, dict_converter=js.Object.fromEntries)
    if transfer is not None:
        _port.postMessage(js_payload, to_js(transfer))
    else:
        _port.postMessage(js_payload)


def _on_port_message(event):
    try:
        data = event.data
        msg_type = getattr(data, "type", None)
        if msg_type == "ping":
            import webcompy
            import webcompy.logging as wc_log
            from webcompy.aio._aio import aio_run
            from webcompy.ports._browser._raw import browser as wc_browser
            from webcompy.utils import ENVIRONMENT, IS_EMSCRIPTEN, IS_WORKER

            wc_log.info("worker probe logging test", IS_WORKER, ENVIRONMENT)

            async def _worker_task():
                try:
                    await asyncio.sleep(0)
                    _send_to_main(
                        {
                            "type": "pong",
                            "echo": str(getattr(data, "value", "")),
                            "running_in_worker": bool(getattr(pyscript, "RUNNING_IN_WORKER", False)),
                            "has_window": hasattr(js, "window"),
                            "has_document": hasattr(js, "document"),
                            "has_console": hasattr(js, "console"),
                            "is_emscripten": bool(IS_EMSCRIPTEN),
                            "is_worker": bool(IS_WORKER),
                            "environment": str(ENVIRONMENT),
                            "browser_is_none": wc_browser is None,
                            "webcompy_loaded": webcompy is not None,
                        }
                    )
                except Exception as exc:
                    _send_to_main({"type": "error", "error": repr(exc)})

            aio_run(_worker_task())
        elif msg_type == "main_buffer":
            buf = data.buffer
            view = js.Uint8Array.new(buf)
            received_bytes = [int(view[i]) for i in range(int(view.length))]

            out_arr = js.Uint8Array.new([10, 20, 30, 40, 50])
            out_buf = out_arr.buffer
            out_len_before = int(out_buf.byteLength)
            _port.postMessage(
                to_js(
                    {
                        "type": "worker_buffer",
                        "main_received": received_bytes,
                        "worker_out_len_before": out_len_before,
                        "buffer": out_buf,
                    },
                    dict_converter=js.Object.fromEntries,
                ),
                to_js([out_buf]),
            )
            out_len_after = int(out_buf.byteLength)
            _send_to_main(
                {
                    "type": "worker_buffer_ack",
                    "worker_out_len_before": out_len_before,
                    "worker_out_len_after": out_len_after,
                }
            )
    except Exception as exc:
        _send_to_main({"type": "error", "error": repr(exc)})


def _on_init(event):
    global _port
    data = event.data
    if not hasattr(data, "type") or getattr(data, "type", None) != "wc_init":
        return
    if not event.ports or int(event.ports.length) < 1:
        return
    _port = event.ports[0]
    msg_proxy = create_proxy(_on_port_message)
    _proxies.append(msg_proxy)
    _port.onmessage = msg_proxy
    _port.start()
    _send_to_main({"type": "ready"})


_init_proxy = create_proxy(_on_init)
_proxies.append(_init_proxy)
xworker.onmessage = _init_proxy
"""


def _build_worker_config(js_mod) -> dict:
    py_script = js_mod.document.querySelector('script[type="py"][config]')
    raw_cfg = json.loads(py_script.getAttribute("config"))
    origin = str(js_mod.location.origin).rstrip("/")

    def _abs_url(url: str) -> str:
        return f"{origin}{url}" if url.startswith("/") else url

    worker_cfg: dict = {
        "sync_main_only": True,
        "experimental_create_proxy": "auto",
        "interpreter": _abs_url(raw_cfg["interpreter"]),
        "lockFileURL": _abs_url(raw_cfg["lockFileURL"]),
    }
    packages = [_abs_url(pkg) for pkg in raw_cfg.get("packages", []) if "webcompy-" in pkg and "webcompy_" not in pkg]
    if packages:
        worker_cfg["packages"] = packages
    files = {
        _abs_url(src): dst
        for src, dst in raw_cfg.get("files", {}).items()
        if "/_webcompy-test/files/webcompy/" in src or ("webcompy-" in src and "webcompy_" not in src)
    }
    if files:
        worker_cfg["files"] = files
    return worker_cfg


async def test_non_coi_pyworker_message_channel_transferable_and_worker_env(app) -> None:
    import js
    from pyodide.ffi import to_js
    from pyscript import PyWorker, ffi

    assert not bool(getattr(js, "crossOriginIsolated", False))

    worker_cfg = _build_worker_config(js)
    blob = js.Blob.new([_WORKER_SCRIPT], to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries))
    blob_url = str(js.URL.createObjectURL(blob))
    worker = PyWorker(blob_url, type="pyodide", config=to_js(worker_cfg, dict_converter=js.Object.fromEntries))

    worker_errors: list[str] = []

    def _on_worker_error(event) -> None:
        err = getattr(event, "error", None)
        worker_errors.append(str(err) if err is not None else str(event))

    worker_error_proxy = ffi.create_proxy(_on_worker_error)
    worker.onerror = worker_error_proxy

    channel = js.MessageChannel.new()
    port1 = channel.port1
    port2 = channel.port2
    incoming: asyncio.Queue[dict] = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def _on_main_message(event) -> None:
        data = event.data
        msg = {"type": str(getattr(data, "type", ""))}
        if msg["type"] == "pong":
            msg.update(
                {
                    "echo": str(data.echo),
                    "running_in_worker": bool(data.running_in_worker),
                    "has_window": bool(data.has_window),
                    "has_document": bool(data.has_document),
                    "has_console": bool(data.has_console),
                    "is_emscripten": bool(data.is_emscripten),
                    "is_worker": bool(data.is_worker),
                    "environment": str(data.environment),
                    "browser_is_none": bool(data.browser_is_none),
                    "webcompy_loaded": bool(data.webcompy_loaded),
                }
            )
        elif msg["type"] == "worker_buffer":
            view = js.Uint8Array.new(data.buffer)
            msg.update(
                {
                    "main_received": [int(x) for x in data.main_received],
                    "worker_out_len_before": int(data.worker_out_len_before),
                    "worker_bytes": [int(view[i]) for i in range(int(view.length))],
                }
            )
        elif msg["type"] == "worker_buffer_ack":
            msg.update(
                {
                    "worker_out_len_before": int(data.worker_out_len_before),
                    "worker_out_len_after": int(data.worker_out_len_after),
                }
            )
        elif msg["type"] == "error":
            msg["error"] = str(data.error)
        loop.call_soon_threadsafe(incoming.put_nowait, msg)

    main_proxy = ffi.create_proxy(_on_main_message)
    port1.onmessage = main_proxy
    port1.start()

    try:
        await asyncio.wait_for(worker.ready, timeout=30.0)
        worker.postMessage(
            to_js({"type": "wc_init"}, dict_converter=js.Object.fromEntries),
            to_js([port2]),
        )

        ready_msg = await asyncio.wait_for(incoming.get(), timeout=15.0)
        assert ready_msg == {"type": "ready"}

        port1.postMessage(to_js({"type": "ping", "value": "hello-worker"}, dict_converter=js.Object.fromEntries))
        pong_msg = await asyncio.wait_for(incoming.get(), timeout=15.0)
        assert pong_msg == {
            "type": "pong",
            "echo": "hello-worker",
            "running_in_worker": True,
            "has_window": False,
            "has_document": False,
            "has_console": True,
            "is_emscripten": True,
            "is_worker": True,
            "environment": "other",
            "browser_is_none": True,
            "webcompy_loaded": True,
        }

        main_arr = js.Uint8Array.new([1, 2, 3, 4])
        main_buf = main_arr.buffer
        assert int(main_buf.byteLength) == 4
        port1.postMessage(
            to_js({"type": "main_buffer", "buffer": main_buf}, dict_converter=js.Object.fromEntries),
            to_js([main_buf]),
        )
        assert int(main_buf.byteLength) == 0

        worker_buf_msg = await asyncio.wait_for(incoming.get(), timeout=15.0)
        worker_ack_msg = await asyncio.wait_for(incoming.get(), timeout=15.0)
        assert worker_buf_msg["type"] == "worker_buffer"
        assert worker_buf_msg["main_received"] == [1, 2, 3, 4]
        assert worker_buf_msg["worker_out_len_before"] == 5
        assert worker_buf_msg["worker_bytes"] == [10, 20, 30, 40, 50]
        assert worker_ack_msg == {
            "type": "worker_buffer_ack",
            "worker_out_len_before": 5,
            "worker_out_len_after": 0,
        }
        assert worker_errors == []
    finally:
        port1.close()
        main_proxy.destroy()
        worker_error_proxy.destroy()
        worker.terminate()
        js.URL.revokeObjectURL(blob_url)
