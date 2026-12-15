"""PyScript browser probes for ``BrowserIndexedDBPort`` on main thread and ``PyWorker``."""

from __future__ import annotations

import asyncio
import json

_WORKER_SCRIPT = """
import os
import sys

for _candidate in ("/home/pyodide/_wc_src", "./_wc_fw", "_wc_fw"):
    if os.path.isdir(_candidate) and _candidate not in sys.path:
        sys.path.insert(0, _candidate)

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


verify_proc = Procedure("verify_idb", _VerifyParams, bytes)
worker = WebWorker("idb-probe-worker")


@worker.bind(verify_proc)
async def _verify_idb(params: _VerifyParams) -> bytes:
    port = inject(INDEXED_DB_PORT_KEY)
    existing = await port.get(params.read_key)
    await port.put(params.write_key, params.payload)
    return existing if existing is not None else b""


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
    packages = [_abs_url(pkg) for pkg in raw_cfg.get("packages", []) if "/webcompy-" in pkg]
    if packages:
        worker_cfg["packages"] = packages
    files = {
        _abs_url(src): dst
        for src, dst in raw_cfg.get("files", {}).items()
        if "/_webcompy-test/files/webcompy/" in src or "/webcompy-" in src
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

    from webcompy.ports._browser._indexed_db import BrowserIndexedDBPort
    from webcompy.ports._browser._worker import BrowserWorkerPort
    from webcompy.worker import WebWorker, WorkerClient

    assert not bool(getattr(js, "crossOriginIsolated", False))

    port = BrowserIndexedDBPort()
    main_payload = b"\x00\xfe\xed\xbe\xef"
    worker_payload = b"\xde\xad\xc0\xde"
    await port.clear(prefix="probe-xthread:")
    await port.put("probe-xthread:from-main", main_payload)

    worker_cfg = _build_worker_config(js)
    blob = js.Blob.new([_WORKER_SCRIPT], to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries))
    blob_url = str(js.URL.createObjectURL(blob))
    worker_port = BrowserWorkerPort()
    worker_decl = WebWorker("idb-probe-worker", script=blob_url, config=worker_cfg, inherit_config=False)
    conn = await asyncio.wait_for(worker_port.spawn(worker_decl), timeout=30.0)
    try:
        client = WorkerClient(conn)
        read_by_worker = await asyncio.wait_for(
            client.call(
                "verify_idb",
                {
                    "read_key": "probe-xthread:from-main",
                    "write_key": "probe-xthread:from-worker",
                    "payload": worker_payload,
                },
            ),
            timeout=20.0,
        )
        assert read_by_worker == main_payload
        assert await port.get("probe-xthread:from-worker") == worker_payload
    finally:
        await conn.close()
        js.URL.revokeObjectURL(blob_url)
        await port.clear(prefix="probe-xthread:")
        port.close()
