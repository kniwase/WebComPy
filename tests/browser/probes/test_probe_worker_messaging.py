"""Non-COI direct Pyodide ``WorkerHost`` + ``MessageChannel`` + ``Transferable`` contract.

Contracts codified as observed on the pinned Pyodide runtime without
``COOP``/``COEP`` headers (``crossOriginIsolated`` is ``False``):

- Spawning a worker via ``globalThis.__webcompy_host__.workerHost.spawn(...)``
  boots cleanly without ``SharedArrayBuffer`` and exposes ``controlPort`` on
  ``globalThis.__webcompy_worker_host__``.
- ``Transferable`` ``ArrayBuffer`` transfer detaches the sender's buffer
  (``byteLength == 0``) and preserves exact byte contents on the receiver in both
  main-to-worker and worker-to-main directions.
- Inside the worker, ``import webcompy`` succeeds without touching ``window`` or
  ``document``, ``IS_BROWSER is True``, ``IS_BROWSER_MAIN is False``,
  ``IS_WORKER is True``, ``IS_SERVER is False``,
  ``ENVIRONMENT == "browser-worker"``, ``browser is None``,
  ``webcompy.logging`` emits cleanly via worker ``js.console``, and
  ``webcompy.aio._aio.aio_run`` schedules coroutines on the worker WebLoop.
- Calling ``handle.terminate()`` tears down the worker cleanly with zero console errors.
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
from pyodide.ffi import create_proxy, to_js

_port = js.__webcompy_worker_host__.controlPort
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
            from webcompy.utils import (
                ENVIRONMENT,
                IS_BROWSER,
                IS_BROWSER_MAIN,
                IS_EMSCRIPTEN,
                IS_SERVER,
                IS_WORKER,
            )

            wc_log.info("worker probe logging test", IS_WORKER, ENVIRONMENT)

            async def _worker_task():
                try:
                    await asyncio.sleep(0)
                    _send_to_main(
                        {
                            "type": "pong",
                            "echo": str(getattr(data, "value", "")),
                            "has_window": hasattr(js, "window"),
                            "has_document": hasattr(js, "document"),
                            "has_console": hasattr(js, "console"),
                            "is_emscripten": bool(IS_EMSCRIPTEN),
                            "is_browser": bool(IS_BROWSER),
                            "is_browser_main": bool(IS_BROWSER_MAIN),
                            "is_worker": bool(IS_WORKER),
                            "is_server": bool(IS_SERVER),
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


_msg_proxy = create_proxy(_on_port_message)
_proxies.append(_msg_proxy)
_port.onmessage = _msg_proxy
_port.start()
_send_to_main({"type": "__webcompy_ready__"})
"""


def _build_worker_pyodide_config(js_mod) -> dict:
    manifest_el = js_mod.document.getElementById("wc-manifest")
    manifest = json.loads(manifest_el.textContent)
    raw_cfg = manifest.get("pyodide", {})
    origin = str(js_mod.location.origin).rstrip("/")

    def _abs_url(url: str) -> str:
        return f"{origin}{url}" if url.startswith("/") else url

    worker_cfg: dict = {
        "index_url": _abs_url(raw_cfg["index_url"]),
    }
    if raw_cfg.get("lockfile_url"):
        worker_cfg["lockfile_url"] = _abs_url(raw_cfg["lockfile_url"])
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


async def test_non_coi_worker_host_message_channel_transferable_and_worker_env(app) -> None:
    import js
    from pyodide.ffi import create_proxy, to_js

    assert not bool(getattr(js, "crossOriginIsolated", False))

    worker_host = js.globalThis.__webcompy_host__.workerHost
    worker_cfg = _build_worker_pyodide_config(js)
    blob = js.Blob.new([_WORKER_SCRIPT], to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries))
    blob_url = str(js.URL.createObjectURL(blob))
    handle = await asyncio.wait_for(
        worker_host.spawn(
            to_js(
                {
                    "name": "probe-worker-msg",
                    "role": "compute",
                    "script_url": blob_url,
                    "pyodide": worker_cfg,
                },
                dict_converter=js.Object.fromEntries,
            )
        ),
        timeout=30.0,
    )

    port1 = handle.port
    worker_errors: list[str] = []

    def _on_worker_error(event) -> None:
        err = getattr(event, "error", None)
        worker_errors.append(str(err) if err is not None else str(event))

    worker_error_proxy = create_proxy(_on_worker_error)
    handle.worker.onerror = worker_error_proxy

    incoming: asyncio.Queue[dict] = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def _on_main_message(event) -> None:
        data = event.data
        msg = {"type": str(getattr(data, "type", ""))}
        if msg["type"] == "pong":
            msg.update(
                {
                    "echo": str(data.echo),
                    "has_window": bool(data.has_window),
                    "has_document": bool(data.has_document),
                    "has_console": bool(data.has_console),
                    "is_emscripten": bool(data.is_emscripten),
                    "is_browser": bool(data.is_browser),
                    "is_browser_main": bool(data.is_browser_main),
                    "is_worker": bool(data.is_worker),
                    "is_server": bool(data.is_server),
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

    main_proxy = create_proxy(_on_main_message)
    port1.onmessage = main_proxy
    port1.start()

    try:
        port1.postMessage(to_js({"type": "ping", "value": "hello-worker"}, dict_converter=js.Object.fromEntries))
        pong_msg = await asyncio.wait_for(incoming.get(), timeout=15.0)
        assert pong_msg == {
            "type": "pong",
            "echo": "hello-worker",
            "has_window": False,
            "has_document": False,
            "has_console": True,
            "is_emscripten": True,
            "is_browser": True,
            "is_browser_main": False,
            "is_worker": True,
            "is_server": False,
            "environment": "browser-worker",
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
        handle.terminate()
        js.URL.revokeObjectURL(blob_url)
