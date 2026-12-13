"""End-to-end PyScript Web Worker RPC, binary transfer, streaming, and lifecycle tests.

Top-level imports stay strictly CPython-importable; browser-only modules
(``js``, ``pyodide``) are imported inside test function bodies.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from dataclasses import dataclass
from typing import Any

from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY
from webcompy.elements.types._element import Element
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY, WORKER_PORT_KEY
from webcompy.rpc import Procedure, RpcError, StreamingProcedure, Subscription, batch, notify
from webcompy.template import render_template
from webcompy.worker import WebWorker, WorkerClient, use_worker

_BROWSER_WORKER_SCRIPT = """
import asyncio
import os
import sys
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass

for _candidate in ("/home/pyodide/_wc_src", "./_wc_fw", "_wc_fw"):
    if os.path.isdir(_candidate) and _candidate not in sys.path:
        sys.path.insert(0, _candidate)

from webcompy.rpc import Procedure, RpcError, StreamingProcedure
from webcompy.worker import WebWorker, run_worker


@dataclass
class _AddParams:
    a: int
    b: int


@dataclass
class _BinReq:
    label: str
    data: bytes
    buf: bytearray


@dataclass
class _BinRes:
    label: str
    reversed_data: bytes
    upper_buf: bytearray


@dataclass
class _CountParams:
    count: int


@dataclass
class _Chunk:
    idx: int
    payload: bytes


_state = {
    "notify_total": 0,
    "cancelled_count": 0,
    "calls": 0,
}

worker = WebWorker("browser-e2e")

add_proc = Procedure("add", _AddParams, int)
echo_bin_proc = Procedure("echo_bin", _BinReq, _BinRes)
crash_proc = Procedure("crash", _CountParams, int)
record_notify_proc = Procedure("record_notify", _CountParams, int)
get_stats_proc = Procedure("get_stats", _CountParams, int)
stream_async_proc = StreamingProcedure("stream_async", _CountParams, _Chunk)
stream_cancel_proc = StreamingProcedure("stream_cancel", _CountParams, _Chunk)
stream_err_proc = StreamingProcedure("stream_err", _CountParams, _Chunk)


@worker.bind(add_proc)
def _add(p: _AddParams) -> int:
    _state["calls"] += 1
    return p.a + p.b


@worker.bind(echo_bin_proc)
async def _echo_bin(p: _BinReq) -> _BinRes:
    return _BinRes(
        label=f"{p.label}:done",
        reversed_data=bytes(p.data[::-1]),
        upper_buf=bytearray(p.buf.upper()),
    )


@worker.bind(crash_proc)
def _crash(p: _CountParams) -> int:
    raise RuntimeError(f"boom:{p.count}")


@worker.bind(record_notify_proc)
def _record_notify(p: _CountParams) -> int:
    _state["notify_total"] += p.count
    return _state["notify_total"]


@worker.bind(get_stats_proc)
def _get_stats(p: _CountParams) -> int:
    if p.count == 1:
        return _state["notify_total"]
    if p.count == 2:
        return _state["cancelled_count"]
    return _state["calls"]


@worker.bind(stream_async_proc)
async def _stream_async(p: _CountParams) -> AsyncIterator[_Chunk]:
    for i in range(p.count):
        await asyncio.sleep(0)
        yield _Chunk(idx=i, payload=f"chunk-{i}".encode())


@worker.bind(stream_cancel_proc)
async def _stream_cancel(p: _CountParams) -> AsyncIterator[_Chunk]:
    try:
        for i in range(p.count):
            yield _Chunk(idx=i, payload=f"tick-{i}".encode())
            await asyncio.sleep(0.05)
    finally:
        _state["cancelled_count"] += 1


@worker.bind(stream_err_proc)
async def _stream_err(p: _CountParams) -> AsyncIterator[_Chunk]:
    yield _Chunk(idx=0, payload=b"head")
    raise RpcError(-32011, "stream boom", {"step": p.count})


run_worker(worker)
"""


@dataclass
class _AddParams:
    a: int
    b: int


@dataclass
class _BinReq:
    label: str
    data: bytes
    buf: bytearray


@dataclass
class _BinRes:
    label: str
    reversed_data: bytes
    upper_buf: bytearray


@dataclass
class _CountParams:
    count: int


@dataclass
class _Chunk:
    idx: int
    payload: bytes


class _BrowserRootHost(Element):
    def _get_belonging_component(self) -> str:
        return ""

    def _get_belonging_components(self) -> tuple[()]:
        return ()


def _build_worker_config(js_mod: Any) -> dict[str, Any]:
    py_script = js_mod.document.querySelector('script[type="py"][config]')
    raw_cfg = json.loads(py_script.getAttribute("config"))
    origin = str(js_mod.location.origin).rstrip("/")

    def _abs_url(url: str) -> str:
        return f"{origin}{url}" if url.startswith("/") else url

    worker_cfg: dict[str, Any] = {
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


async def test_browser_worker_rpc_transferables_streams_batch_notify_and_errors(app) -> None:
    import js
    from pyodide.ffi import to_js

    assert not bool(getattr(js, "crossOriginIsolated", False))

    worker_cfg = _build_worker_config(js)
    blob = js.Blob.new([_BROWSER_WORKER_SCRIPT], to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries))
    blob_url = str(js.URL.createObjectURL(blob))

    port = inject(WORKER_PORT_KEY)
    assert port.noop is False

    worker_decl = WebWorker("browser-e2e", script=blob_url, config=worker_cfg, inherit_config=False)
    client: WorkerClient | None = None

    add_proc = Procedure("add", _AddParams, int)
    echo_bin_proc = Procedure("echo_bin", _BinReq, _BinRes)
    crash_proc = Procedure("crash", _CountParams, int)
    missing_proc = Procedure("missing", _CountParams, int)
    record_notify_proc = Procedure("record_notify", _CountParams, int)
    get_stats_proc = Procedure("get_stats", _CountParams, int)
    stream_async_proc = StreamingProcedure("stream_async", _CountParams, _Chunk)
    stream_cancel_proc = StreamingProcedure("stream_cancel", _CountParams, _Chunk)
    stream_err_proc = StreamingProcedure("stream_err", _CountParams, _Chunk)
    sub = Subscription("ticker", _CountParams, int)

    try:
        conn = await asyncio.wait_for(port.spawn(worker_decl), timeout=30.0)
        client = WorkerClient(conn)
        assert await asyncio.wait_for(add_proc(client, _AddParams(a=19, b=23)), timeout=20.0) == 42

        src_mv = memoryview(bytearray(b"wxyz"))
        bin_res = await asyncio.wait_for(
            echo_bin_proc(
                client,
                _BinReq(label="bin", data=src_mv.tobytes(), buf=bytearray(b"hello")),
            ),
            timeout=20.0,
        )
        assert bin_res == _BinRes(label="bin:done", reversed_data=b"zyxw", upper_buf=bytearray(b"HELLO"))
        assert isinstance(bin_res.upper_buf, bytearray)

        bin_batch = await batch(
            echo_bin_proc(client, _BinReq(label="b1", data=b"12", buf=bytearray(b"aa"))),
            echo_bin_proc(client, _BinReq(label="b2", data=b"345", buf=bytearray(b"bb"))),
        )
        assert bin_batch == (
            _BinRes(label="b1:done", reversed_data=b"21", upper_buf=bytearray(b"AA")),
            _BinRes(label="b2:done", reversed_data=b"543", upper_buf=bytearray(b"BB")),
        )

        mixed_batch = await batch(
            add_proc(client, _AddParams(a=2, b=3)),
            missing_proc(client, _CountParams(0)),
            crash_proc(client, _CountParams(99)),
            return_exceptions=True,
        )
        assert mixed_batch[0] == 5
        assert isinstance(mixed_batch[1], RpcError)
        assert mixed_batch[1].code == -32601
        assert isinstance(mixed_batch[2], RpcError)
        assert mixed_batch[2].code == -32603
        assert mixed_batch[2].message == "Internal error"

        await notify(record_notify_proc(client, _CountParams(11)), record_notify_proc(client, _CountParams(22)))
        for _ in range(40):
            total = await get_stats_proc(client, _CountParams(1))
            if total == 33:
                break
            await asyncio.sleep(0.05)
        assert await get_stats_proc(client, _CountParams(1)) == 33

        sub_error: RpcError | None = None
        try:
            sub(client, _CountParams(1))
        except RpcError as exc:
            sub_error = exc
        assert sub_error is not None
        assert "Subscriptions are not supported" in str(sub_error)

        chunks = [c async for c in stream_async_proc(client, _CountParams(3))]
        assert chunks == [
            _Chunk(idx=0, payload=b"chunk-0"),
            _Chunk(idx=1, payload=b"chunk-1"),
            _Chunk(idx=2, payload=b"chunk-2"),
        ]

        cancellable = stream_cancel_proc(client, _CountParams(20))
        first = await cancellable.__anext__()
        assert first == _Chunk(idx=0, payload=b"tick-0")
        cancellable.close()
        for _ in range(40):
            if await get_stats_proc(client, _CountParams(2)) >= 1:
                break
            await asyncio.sleep(0.05)
        assert await get_stats_proc(client, _CountParams(2)) >= 1

        err_stream = stream_err_proc(client, _CountParams(7))
        assert await err_stream.__anext__() == _Chunk(idx=0, payload=b"head")
        stream_error: RpcError | None = None
        try:
            await err_stream.__anext__()
        except RpcError as exc:
            stream_error = exc
        assert stream_error is not None
        assert stream_error.code == -32011
        assert "stream boom" in stream_error.message
        assert stream_error.data == {"step": 7}

        await client.close()
        assert client.closed is True
        closed_error: RpcError | None = None
        try:
            await add_proc(client, _AddParams(a=1, b=1))
        except RpcError as exc:
            closed_error = exc
        assert closed_error is not None
        assert "closed" in str(closed_error)
    finally:
        if client is not None and not client.closed:
            await client.close()
        js.URL.revokeObjectURL(blob_url)


async def test_browser_use_worker_shared_pooling_and_teardown(app, dom_root) -> None:
    import js
    from pyodide.ffi import to_js

    worker_cfg = _build_worker_config(js)
    blob = js.Blob.new([_BROWSER_WORKER_SCRIPT], to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries))
    blob_url = str(js.URL.createObjectURL(blob))
    worker_decl = WebWorker("browser-pooled", script=blob_url, config=worker_cfg, inherit_config=False)

    clients: dict[str, WorkerClient] = {}

    @define_component()
    def SharedWorkerUserA(context: ComponentContext[None]):
        clients["a"] = use_worker(worker_decl, shared=True)
        return render_template("<span>A</span>", {})

    @define_component()
    def SharedWorkerUserB(context: ComponentContext[None]):
        clients["b"] = use_worker(worker_decl, shared=True)
        return render_template("<span>B</span>", {})

    @define_component()
    def DedicatedWorkerUser(context: ComponentContext[None]):
        clients["c"] = use_worker(worker_decl, shared=False)
        return render_template("<span>C</span>", {})

    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
    dom_port = inject(DOM_PORT_KEY)
    pool = inject(_WORKER_CLIENT_POOL_KEY)
    host = _BrowserRootHost("div")
    host._node_cache = dom_port.query_selector("[data-webcompy-test-root]")
    host._mounted = True

    comp_a = SharedWorkerUserA(None)
    comp_b = SharedWorkerUserB(None)
    comp_c = DedicatedWorkerUser(None)
    add_proc = Procedure("add", _AddParams, int)
    get_stats_proc = Procedure("get_stats", _CountParams, int)

    try:
        for idx, comp in enumerate((comp_a, comp_b, comp_c)):
            comp._parent = host
            comp._node_idx = idx
            await comp._render()
        await scheduler.await_pending()

        assert len(pool._shared) == 1
        assert len(pool._dedicated) == 1
        assert pool._shared["browser-pooled"][2] == 2

        assert await add_proc(clients["a"], _AddParams(a=10, b=5)) == 15
        # Shared sibling observes same stateful worker call counter
        assert await get_stats_proc(clients["b"], _CountParams(3)) == 1
        # Dedicated client spawns an isolated worker whose call counter starts at 0
        assert await get_stats_proc(clients["c"], _CountParams(3)) == 0

        # Unmounting first shared sibling keeps shared connection alive for sibling B
        comp_a._remove_element()
        assert clients["a"].closed is True
        assert clients["b"].closed is False
        assert pool._shared["browser-pooled"][2] == 1
        assert await add_proc(clients["b"], _AddParams(a=20, b=22)) == 42

        # Unmounting remaining components closes shared & dedicated worker connections cleanly
        comp_b._remove_element()
        comp_c._remove_element()
        assert clients["b"].closed is True
        assert clients["c"].closed is True
        assert pool._shared == {}
        assert len(pool._dedicated) == 0
    finally:
        for comp in (comp_a, comp_b, comp_c):
            with contextlib.suppress(Exception):
                comp._remove_element()
        for client in clients.values():
            if not client.closed:
                await client.close()
        js.URL.revokeObjectURL(blob_url)


_MERGE_WORKER_SCRIPT = """
import importlib.util
import os
import sys
from dataclasses import dataclass

for _candidate in ("/home/pyodide/_wc_src", "./_wc_fw", "_wc_fw", "."):
    if os.path.isdir(_candidate) and _candidate not in sys.path:
        sys.path.insert(0, _candidate)

from webcompy.rpc import Procedure
from webcompy.worker import WebWorker, run_worker


@dataclass
class _InspectParams:
    mode: str


inspect_proc = Procedure("inspect_merge", _InspectParams, str)
worker = WebWorker("merge-check")


@worker.bind(inspect_proc)
def _inspect(p: _InspectParams) -> str:
    micropip_loaded = "micropip" in sys.modules
    if p.mode == "merge":
        import _wc_meta_helper
        import _wc_override_helper
        import _wc_page_helper

        return (
            f"{_wc_page_helper.VALUE}|{_wc_meta_helper.VALUE}|"
            f"{_wc_override_helper.VALUE}|micropip={micropip_loaded}"
        )
    if p.mode == "no_meta":
        import _wc_override_helper
        import _wc_page_helper

        has_meta = importlib.util.find_spec("_wc_meta_helper") is not None
        return (
            f"{_wc_page_helper.VALUE}|has_meta={has_meta}|"
            f"{_wc_override_helper.VALUE}|micropip={micropip_loaded}"
        )
    has_page = importlib.util.find_spec("_wc_page_helper") is not None
    has_meta = importlib.util.find_spec("_wc_meta_helper") is not None
    return f"has_page={has_page}|has_meta={has_meta}|micropip={micropip_loaded}"


run_worker(worker)
"""


@dataclass
class _InspectParams:
    mode: str


def _build_zero_package_webcompy_config(js_mod: Any) -> dict[str, Any]:
    py_script = js_mod.document.querySelector('script[type="py"][config]')
    raw_cfg = json.loads(py_script.getAttribute("config"))
    origin = str(js_mod.location.origin).rstrip("/")

    def _abs_url(url: str) -> str:
        return f"{origin}{url}" if url.startswith("/") and not url.startswith("//") else url

    files = {
        _abs_url(src): dst
        for src, dst in raw_cfg.get("files", {}).items()
        if "/_webcompy-test/files/webcompy/" in src or "/webcompy-" in src
    }
    if not files:
        for pkg in raw_cfg.get("packages", []):
            pkg_str = str(pkg)
            if "/webcompy-" in pkg_str:
                files[_abs_url(pkg_str)] = "./_wc_fw/*"
    return {
        "sync_main_only": True,
        "experimental_create_proxy": "auto",
        "interpreter": _abs_url(raw_cfg["interpreter"]),
        "lockFileURL": _abs_url(raw_cfg["lockFileURL"]),
        "files": files,
    }


def _make_python_blob(js_mod: Any, to_js: Any, source: str) -> str:
    blob = js_mod.Blob.new([source], to_js({"type": "text/python"}, dict_converter=js_mod.Object.fromEntries))
    return str(js_mod.URL.createObjectURL(blob))


async def test_browser_worker_layered_config_merge_and_zero_micropip(app) -> None:
    import js
    from pyodide.ffi import to_js

    py_script = js.document.querySelector('script[type="py"][config]')
    original_config_attr = py_script.getAttribute("config")
    base_cfg = _build_zero_package_webcompy_config(js)

    blob_urls: list[str] = []
    meta_el: Any = None
    client: WorkerClient | None = None
    try:
        page_helper_url = _make_python_blob(js, to_js, 'VALUE = "from-page"\n')
        meta_helper_url = _make_python_blob(js, to_js, 'VALUE = "from-meta"\n')
        override_helper_url = _make_python_blob(js, to_js, 'VALUE = "from-override"\n')
        worker_url = _make_python_blob(js, to_js, _MERGE_WORKER_SCRIPT)
        blob_urls.extend([page_helper_url, meta_helper_url, override_helper_url, worker_url])

        page_cfg = dict(base_cfg)
        page_cfg["files"] = {**base_cfg["files"], page_helper_url: "./_wc_page_helper.py"}
        py_script.setAttribute("config", json.dumps(page_cfg))

        meta_el = js.document.createElement("meta")
        meta_el.setAttribute("name", "webcompy-worker-configs")
        meta_el.setAttribute(
            "content",
            json.dumps({"merge-e2e": {"files": {meta_helper_url: "./_wc_meta_helper.py"}}}),
        )
        js.document.head.appendChild(meta_el)

        worker_decl = WebWorker(
            "merge-e2e",
            script=worker_url,
            config={"files": {override_helper_url: "./_wc_override_helper.py"}},
        )
        port = inject(WORKER_PORT_KEY)
        conn = await asyncio.wait_for(port.spawn(worker_decl), timeout=30.0)
        client = WorkerClient(conn)
        inspect_proc = Procedure("inspect_merge", _InspectParams, str)
        result = await asyncio.wait_for(inspect_proc(client, _InspectParams(mode="merge")), timeout=20.0)
        assert result == "from-page|from-meta|from-override|micropip=False"
    finally:
        if client is not None and not client.closed:
            await client.close()
        if meta_el is not None:
            meta_el.remove()
        py_script.setAttribute("config", original_config_attr)
        for url in blob_urls:
            js.URL.revokeObjectURL(url)


async def test_browser_worker_inherit_config_false_skips_page_and_meta_while_resolving_script(app) -> None:
    import js
    from pyodide.ffi import to_js

    py_script = js.document.querySelector('script[type="py"][config]')
    original_config_attr = py_script.getAttribute("config")
    base_cfg = _build_zero_package_webcompy_config(js)

    blob_urls: list[str] = []
    configs_meta_el: Any = None
    workers_meta_el: Any = None
    existing_workers_meta: Any = None
    original_workers_meta_content: str | None = None
    client: WorkerClient | None = None
    try:
        page_helper_url = _make_python_blob(js, to_js, 'VALUE = "from-page"\n')
        worker_url = _make_python_blob(js, to_js, _MERGE_WORKER_SCRIPT)
        blob_urls.extend([page_helper_url, worker_url])

        page_cfg = dict(base_cfg)
        page_cfg["files"] = {**base_cfg["files"], page_helper_url: "./_wc_page_helper.py"}
        py_script.setAttribute("config", json.dumps(page_cfg))

        configs_meta_el = js.document.createElement("meta")
        configs_meta_el.setAttribute("name", "webcompy-worker-configs")
        configs_meta_el.setAttribute("content", "{malformed json should be ignored when inherit_config=False")
        js.document.head.appendChild(configs_meta_el)

        existing_workers_meta = js.document.querySelector('meta[name="webcompy-workers"]')
        if existing_workers_meta is not None:
            raw_content = existing_workers_meta.getAttribute("content") or "{}"
            original_workers_meta_content = str(raw_content)
            merged_workers = dict(json.loads(original_workers_meta_content))
            merged_workers["isolated-e2e"] = worker_url
            existing_workers_meta.setAttribute("content", json.dumps(merged_workers))
        else:
            workers_meta_el = js.document.createElement("meta")
            workers_meta_el.setAttribute("name", "webcompy-workers")
            workers_meta_el.setAttribute("content", json.dumps({"isolated-e2e": worker_url}))
            js.document.head.appendChild(workers_meta_el)

        worker_decl = WebWorker(
            "isolated-e2e",
            entrypoint="dummy.workers:isolated",
            config=base_cfg,
            inherit_config=False,
        )
        port = inject(WORKER_PORT_KEY)
        conn = await asyncio.wait_for(port.spawn(worker_decl), timeout=30.0)
        client = WorkerClient(conn)
        inspect_proc = Procedure("inspect_merge", _InspectParams, str)
        result = await asyncio.wait_for(inspect_proc(client, _InspectParams(mode="isolated")), timeout=20.0)
        assert result == "has_page=False|has_meta=False|micropip=False"
    finally:
        if client is not None and not client.closed:
            await client.close()
        if configs_meta_el is not None:
            configs_meta_el.remove()
        if existing_workers_meta is not None and original_workers_meta_content is not None:
            existing_workers_meta.setAttribute("content", original_workers_meta_content)
        if workers_meta_el is not None:
            workers_meta_el.remove()
        py_script.setAttribute("config", original_config_attr)
        for url in blob_urls:
            js.URL.revokeObjectURL(url)


async def test_browser_worker_inherit_config_without_worker_configs_meta_handles_jsnull(app) -> None:
    import js
    from pyodide.ffi import to_js

    py_script = js.document.querySelector('script[type="py"][config]')
    original_config_attr = py_script.getAttribute("config")
    base_cfg = _build_zero_package_webcompy_config(js)

    blob_urls: list[str] = []
    client: WorkerClient | None = None
    try:
        assert not js.document.querySelector('meta[name="webcompy-worker-configs"]')
        page_helper_url = _make_python_blob(js, to_js, 'VALUE = "from-page"\n')
        override_helper_url = _make_python_blob(js, to_js, 'VALUE = "from-override"\n')
        worker_url = _make_python_blob(js, to_js, _MERGE_WORKER_SCRIPT)
        blob_urls.extend([page_helper_url, override_helper_url, worker_url])

        page_cfg = dict(base_cfg)
        page_cfg["files"] = {**base_cfg["files"], page_helper_url: "./_wc_page_helper.py"}
        py_script.setAttribute("config", json.dumps(page_cfg))

        worker_decl = WebWorker(
            "no-meta-e2e",
            script=worker_url,
            config={"files": {override_helper_url: "./_wc_override_helper.py"}},
        )
        port = inject(WORKER_PORT_KEY)
        conn = await asyncio.wait_for(port.spawn(worker_decl), timeout=30.0)
        client = WorkerClient(conn)
        inspect_proc = Procedure("inspect_merge", _InspectParams, str)
        result = await asyncio.wait_for(inspect_proc(client, _InspectParams(mode="no_meta")), timeout=20.0)
        assert result == "from-page|has_meta=False|from-override|micropip=False"
    finally:
        if client is not None and not client.closed:
            await client.close()
        py_script.setAttribute("config", original_config_attr)
        for url in blob_urls:
            js.URL.revokeObjectURL(url)


async def test_browser_worker_peer_channel_single_writer_and_zero_main_relay(app) -> None:
    import contextlib

    import js
    from pyodide.ffi import to_js

    from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY
    from webcompy.worker import use_worker

    assert not bool(getattr(js, "crossOriginIsolated", False)), (
        "Expected non-COI test harness environment (crossOriginIsolated == False)"
    )

    py_script = js.document.querySelector('script[type="py"][config]')
    original_config_attr = py_script.getAttribute("config")
    base_cfg = _build_zero_package_webcompy_config(js)

    from dataclasses import dataclass

    @dataclass
    class _DbPutParams:
        key: str
        data: bytes
        buf: bytearray

    @dataclass
    class _DbPutResult:
        writes: int
        upper: bytearray
        stored: bytes

    @dataclass
    class _DbGetParams:
        key: str

    @dataclass
    class _CompParams:
        key: str
        data: bytes
        buf: bytearray

    @dataclass
    class _CompResult:
        writes: int
        echo: bytes
        upper: bytearray

    db_worker_script = """
import sys
from dataclasses import dataclass

for _p in ("/home/pyodide/_wc_src", "./_wc_fw", "_wc_fw"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from webcompy.rpc import Procedure
from webcompy.worker import WebWorker, run_worker

@dataclass
class _DbPutParams:
    key: str
    data: bytes
    buf: bytearray

@dataclass
class _DbPutResult:
    writes: int
    upper: bytearray
    stored: bytes

@dataclass
class _DbGetParams:
    key: str

db_worker = WebWorker("local-db")
_rows: dict[str, bytes] = {}
_state = {"writes": 0}

db_put = Procedure("db_put", _DbPutParams, _DbPutResult)
db_get = Procedure("db_get", _DbGetParams, bytes)

@db_worker.bind(db_put)
def _put(req: _DbPutParams) -> _DbPutResult:
    _rows[req.key] = bytes(req.data)[::-1]
    _state["writes"] += 1
    return _DbPutResult(
        writes=_state["writes"],
        upper=bytearray(bytes(req.buf).upper()),
        stored=_rows[req.key],
    )

@db_worker.bind(db_get)
def _get(req: _DbGetParams) -> bytes:
    return _rows.get(req.key, b"")

run_worker(db_worker)
"""

    compute_worker_script = """
import sys
from dataclasses import dataclass

for _p in ("/home/pyodide/_wc_src", "./_wc_fw", "_wc_fw"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from webcompy.rpc import Procedure
from webcompy.worker import WebWorker, inject_worker_peer, run_worker

@dataclass
class _DbPutParams:
    key: str
    data: bytes
    buf: bytearray

@dataclass
class _DbPutResult:
    writes: int
    upper: bytearray
    stored: bytes

@dataclass
class _DbGetParams:
    key: str

@dataclass
class _CompParams:
    key: str
    data: bytes
    buf: bytearray

@dataclass
class _CompResult:
    writes: int
    echo: bytes
    upper: bytearray

compute_worker = WebWorker("compute")
db_put = Procedure("db_put", _DbPutParams, _DbPutResult)
db_get = Procedure("db_get", _DbGetParams, bytes)
compute_store = Procedure("compute_store", _CompParams, _CompResult)

@compute_worker.bind(compute_store)
async def _compute_store(req: _CompParams) -> _CompResult:
    peer = inject_worker_peer("local-db", shared=True)
    put_res = await db_put(
        peer,
        _DbPutParams(
            key=req.key,
            data=bytes(req.data),
            buf=bytearray(req.buf),
        ),
    )
    loaded = await db_get(peer, _DbGetParams(key=req.key))
    return _CompResult(
        writes=put_res.writes,
        echo=bytes(loaded),
        upper=bytearray(put_res.upper),
    )

run_worker(compute_worker)
"""

    blob_urls: list[str] = []
    ui_db: WorkerClient | None = None
    compute_client: WorkerClient | None = None
    port = inject(WORKER_PORT_KEY)
    orig_bridge_peer = port.bridge_peer
    try:
        py_script.setAttribute("config", json.dumps(base_cfg))
        db_url = _make_python_blob(js, to_js, db_worker_script)
        compute_url = _make_python_blob(js, to_js, compute_worker_script)
        blob_urls.extend([db_url, compute_url])

        db_decl = WebWorker("local-db", script=db_url)
        compute_decl = WebWorker("compute", script=compute_url)

        ui_db = use_worker(db_decl, shared=True)
        compute_client = use_worker(compute_decl, shared=True)

        db_conn = await asyncio.wait_for(ui_db._session.ensure_connected(), timeout=30.0)
        comp_conn = await asyncio.wait_for(compute_client._session.ensure_connected(), timeout=30.0)

        bridge_calls: list[tuple[int, str | None]] = []

        def _spy_bridge(caller: Any, target: Any, *, req_id: int, lease_id: str | None = None) -> None:
            bridge_calls.append((req_id, lease_id))
            orig_bridge_peer(caller, target, req_id=req_id, lease_id=lease_id)

        port.bridge_peer = _spy_bridge  # type: ignore[method-assign]

        db_put = Procedure("db_put", _DbPutParams, _DbPutResult)
        db_get = Procedure("db_get", _DbGetParams, bytes)
        compute_store = Procedure("compute_store", _CompParams, _CompResult)

        first = await asyncio.wait_for(
            db_put(ui_db, _DbPutParams(key="alpha", data=b"ab", buf=bytearray(b"ui"))),
            timeout=20.0,
        )
        assert first.writes == 1
        assert first.upper == bytearray(b"UI")

        db_main_sent_rpc: list[str] = []
        db_main_recv_rpc: list[str] = []
        orig_db_send = db_conn.send
        orig_db_on_msg = ui_db._session._on_message

        def _spy_db_send(payload: str, buffers: Any = ()) -> None:
            db_main_sent_rpc.append(payload)
            orig_db_send(payload, buffers)

        def _spy_db_on_msg(raw_frame: str, buffers: tuple[bytes, ...]) -> None:
            db_main_recv_rpc.append(raw_frame)
            orig_db_on_msg(raw_frame, buffers)

        db_conn.send = _spy_db_send  # type: ignore[method-assign]
        db_conn.on_message(_spy_db_on_msg)

        p2p_res_1 = await asyncio.wait_for(
            compute_store(
                compute_client,
                _CompParams(key="beta", data=b"\x01\x02\x03\x04", buf=bytearray(b"p2p")),
            ),
            timeout=30.0,
        )
        assert p2p_res_1.writes == 2
        assert p2p_res_1.echo == b"\x04\x03\x02\x01"
        assert bytes(p2p_res_1.upper) == b"P2P"

        p2p_res_2 = await asyncio.wait_for(
            compute_store(
                compute_client,
                _CompParams(key="gamma", data=b"xy", buf=bytearray(b"ok")),
            ),
            timeout=20.0,
        )
        assert p2p_res_2.writes == 3
        assert p2p_res_2.echo == b"yx"
        assert bytes(p2p_res_2.upper) == b"OK"

        assert len(bridge_calls) == 1
        assert bridge_calls[0][1] is None
        assert db_main_sent_rpc == []
        assert db_main_recv_rpc == []

        shared_from_ui = await asyncio.wait_for(db_get(ui_db, _DbGetParams(key="beta")), timeout=20.0)
        assert shared_from_ui == b"\x04\x03\x02\x01"
        assert len(db_main_sent_rpc) == 1
        assert len(db_main_recv_rpc) == 1
        assert not comp_conn.closed if hasattr(comp_conn, "closed") else comp_conn.ready
    finally:
        port.bridge_peer = orig_bridge_peer  # type: ignore[method-assign]
        for handle in (ui_db, compute_client):
            if handle is not None and not handle.closed:
                with contextlib.suppress(Exception):
                    await handle.close()
        with contextlib.suppress(Exception):
            pool = inject(_WORKER_CLIENT_POOL_KEY, default=None)
            if pool is not None:
                pool.dispose()
        py_script.setAttribute("config", original_config_attr)
        for url in blob_urls:
            with contextlib.suppress(Exception):
                js.URL.revokeObjectURL(url)
