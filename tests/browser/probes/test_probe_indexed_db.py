"""PyScript browser probes for ``BrowserIndexedDBPort`` on main thread and ``PyWorker``."""

from __future__ import annotations

import json

_WORKER_SCRIPT = """
import os
import sys

if os.path.isdir("/home/pyodide/_wc_src") and "/home/pyodide/_wc_src" not in sys.path:
    sys.path.insert(0, "/home/pyodide/_wc_src")

from dataclasses import dataclass
from webcompy.di import inject
from webcompy.ports import INDEXED_DB_PORT_KEY
from webcompy.rpc import Procedure
from webcompy.worker import WebWorker, run_worker


@dataclass
class _VerifyParams:
    read_key: str
    write_key: str
    payload: bytes


verify_proc = Procedure("verify_idb", _VerifyParams, bytes | None)
worker = WebWorker("idb-probe-worker")


@worker.bind(verify_proc)
async def _verify_idb(params: _VerifyParams) -> bytes | None:
    port = inject(INDEXED_DB_PORT_KEY)
    existing = await port.get(params.read_key)
    await port.put(params.write_key, params.payload)
    return existing


_server = run_worker(worker)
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


async def test_browser_indexed_db_main_thread_binary_crud_and_prefix(app) -> None:
    from webcompy.ports._browser._indexed_db import BrowserIndexedDBPort

    port = BrowserIndexedDBPort()
    try:
        await port.clear(prefix="probe-main:")
        await port.put("probe-main:a", b"\x00\xff\x10")
        await port.put("probe-main:b", bytearray(b"123"))
        await port.put("probe-main-other:c", memoryview(b"999"))

        assert await port.get("probe-main:a") == b"\x00\xff\x10"
        assert await port.get("probe-main:b") == b"123"
        assert await port.get("probe-main:missing") is None
        assert sorted(await port.keys(prefix="probe-main:")) == ["probe-main:a", "probe-main:b"]

        await port.delete("probe-main:b")
        assert await port.get("probe-main:b") is None

        await port.clear(prefix="probe-main:")
        assert await port.keys(prefix="probe-main:") == []
        assert await port.get("probe-main-other:c") == b"999"
    finally:
        await port.clear(prefix="probe-main-other:")
        port.close()


async def test_browser_indexed_db_cross_thread_main_and_pyworker(app) -> None:
    import js
    from pyodide.ffi import to_js
    from pyscript import PyWorker, ffi

    from webcompy.ports._browser._indexed_db import BrowserIndexedDBPort
    from webcompy.ports._browser._worker import _BrowserWorkerConnection
    from webcompy.worker._client import WorkerClient

    assert not bool(getattr(js, "crossOriginIsolated", False))

    port = BrowserIndexedDBPort()
    main_payload = b"\x00\xfe\xed\xbe\xef"
    worker_payload = b"\xde\xad\xc0\xde"
    await port.clear(prefix="probe-xthread:")
    await port.put("probe-xthread:from-main", main_payload)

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
    conn = _BrowserWorkerConnection("idb-probe-worker", worker, port1, port2)

    try:
        await worker.ready
        worker.postMessage(
            to_js({"type": "wc_init"}, dict_converter=js.Object.fromEntries),
            to_js([port2]),
        )
        await conn.wait_ready()
        client = WorkerClient(conn)
        read_by_worker = await client.call(
            "verify_idb",
            {
                "read_key": "probe-xthread:from-main",
                "write_key": "probe-xthread:from-worker",
                "payload": worker_payload,
            },
        )
        assert read_by_worker == main_payload
        assert await port.get("probe-xthread:from-worker") == worker_payload
        assert worker_errors == []
    finally:
        await conn.close()
        worker.onerror = None
        worker_error_proxy.destroy()
        worker.terminate()
        js.URL.revokeObjectURL(blob_url)
        await port.clear(prefix="probe-xthread:")
        port.close()
