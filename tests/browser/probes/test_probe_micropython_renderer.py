"""Non-COI MicroPython main-thread renderer, Approach 1A gate, and Phase 1-to-2 probe contracts.

Contracts codified as observed on PyScript MicroPython (``type="mpy"``) paired with
Pyodide App and Compute ``PyWorker`` instances without ``COOP``/``COEP`` headers:

- ``is_js_nullish`` treats both Python ``None``, truthy ``js.undefined``, and JS
  ``null`` as nullish, while collection traversal reads ``int(col.length)``.
- 50 consecutive DOM exceptions routed through Approach 1A ``JsGate`` raise
  Python ``JsError`` with ``.name`` and ``.message`` while leaving the MicroPython
  WASM stack and ``asyncio`` event loop intact with zero ``pageerror`` events.
- DOM Security Gatekeeper blocks ``<script>``, ``on*``, control-stripped
  ``javascript:`` URIs, and ``pr innerHTML`` with structured ``SecurityError``
  ``dom_err`` reports forwarded to ``WorkerAppRenderContext.dom_errors`` while
  continuing remaining valid ops in the same JSONL batch.
- Phase 1 ``wc-manifest`` toggles DOM synchronously and queues early ``replay``
  clicks for lossless handoff onto the hydrated ``WorkerAppRenderContext``.
- 500-op JSONL patch batches apply in sub-frame time, and ``wc_peer_*``
  Compute Worker brokering delivers direct ``MessageChannel`` P2P byte payloads
  with ``0`` MicroPython ``wc_rpc`` relay frames and zero console errors.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from typing import Any

_APP_WORKER_SCRIPT = """
import asyncio
import os
import sys

for _candidate in ("/home/pyodide/_wc_src", "./_wc_fw", "_wc_fw"):
    if os.path.isdir(_candidate) and _candidate not in sys.path:
        sys.path.insert(0, _candidate)

from dataclasses import dataclass
from polyscript import xworker
from pyodide.ffi import create_proxy
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.app._worker_context import boot_worker_app
from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements import html
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy.ports._remote._protocol import make_patch_message
from webcompy.ports._remote._transport import MessagePortRemoteTransport
from webcompy.rpc import Procedure
from webcompy.signal import Signal
from webcompy.worker import WebWorker, use_worker

@dataclass
class _BytesReq:
    data: bytes

@dataclass
class _BytesRes:
    result: bytes

reverse_proc = Procedure("reverse_upper", _BytesReq, _BytesRes)
compute_def = WebWorker("compute")

@define_component()
def ProbeRoot(context: ComponentContext):
    count = Signal(0)
    err_summary = Signal("pending")
    p2p_summary = Signal("pending")
    safe_label = Signal("Initial")

    compute_client = use_worker(compute_def)

    def _on_inc(_ev):
        count.value += 1

    async def _on_run_checks(_ev):
        dom = inject(DOM_PORT_KEY)
        unsafe_batch = [
            ["cr", "wbad1", "script"],
            ["at", "safe-link", "onclick", "alert(1)"],
            ["at", "safe-link", "href", "  java\\tscript:alert(1)"],
            ["pr", "safe-link", "innerHTML", "<img onerror=alert(1)>"],
            ["tx", "safe-link", "Safe text"],
        ]
        dom._transport.send_control(make_patch_message(9001, unsafe_batch))

        bulk_ops = [["cr", f"wb{i}", "li"] for i in range(125)]
        bulk_ops.extend(["at", f"wb{i}", "data-i", str(i)] for i in range(125))
        bulk_ops.extend(["tx", f"wb{i}", f"item-{i}"] for i in range(125))
        bulk_ops.extend(["ins", "bulk-list", f"wb{i}", None] for i in range(125))
        dom._transport.send_control(make_patch_message(9002, bulk_ops))

        res = await reverse_proc(compute_client, _BytesReq(data=b"hello-mpy-p2p"))
        p2p_summary.value = res.result.decode("ascii")
        await asyncio.sleep(0.05)
        err_summary.value = f"{len(app_ctx.dom_errors)}:{app_ctx.dom_errors[0].name if app_ctx.dom_errors else ''}"

    def _on_run_click(ev):
        asyncio.create_task(_on_run_checks(ev))

    return html.DIV(
        {"data-wc-id": "root-box"},
        html.BUTTON({"id": "nav-btn", "data-wc-id": "nav-btn", "type": "button"}, "Menu"),
        html.DIV({"id": "panel-box", "data-wc-id": "panel-box"}, "Panel"),
        html.BUTTON({"id": "inc-btn", "data-wc-id": "inc-btn", "type": "button", "@click": _on_inc}, "Inc"),
        html.SPAN({"id": "count-out", "data-wc-id": "count-out"}, count),
        html.A({"id": "safe-link", "data-wc-id": "safe-link", "href": "/ok"}, safe_label),
        html.BUTTON(
            {"id": "checks-btn", "data-wc-id": "checks-btn", "type": "button", "@click": _on_run_click},
            "Checks",
        ),
        html.SPAN({"id": "p2p-out", "data-wc-id": "p2p-out"}, p2p_summary),
        html.SPAN({"id": "err-out", "data-wc-id": "err-out"}, err_summary),
        html.UL({"id": "bulk-list", "data-wc-id": "bulk-list"}),
    )

app = WebComPyApp(
    root_component=ProbeRoot,
    config=WebComPyAppConfig(base_url="", selector="#wcp-mpy-probe-app"),
)

app_ctx = None
_boot_task = None

async def _boot(transport):
    global app_ctx
    boot_task = asyncio.create_task(boot_worker_app(app, transport))
    await asyncio.sleep(0)
    transport.send_control({"type": "__webcompy_ready__"})
    app_ctx = await boot_task

def _on_init(event):
    global _boot_task
    data = getattr(event, "data", None)
    if str(getattr(data, "type", "")) != "wc_init":
        return
    ports = getattr(event, "ports", None)
    if not ports or int(ports.length) < 1:
        return
    transport = MessagePortRemoteTransport(ports[0])
    _boot_task = asyncio.create_task(_boot(transport))

_init_proxy = create_proxy(_on_init)
xworker.onmessage = _init_proxy
"""

_COMPUTE_WORKER_SCRIPT = """
import os
import sys

for _candidate in ("/home/pyodide/_wc_src", "./_wc_fw", "_wc_fw"):
    if os.path.isdir(_candidate) and _candidate not in sys.path:
        sys.path.insert(0, _candidate)

from dataclasses import dataclass
from webcompy.rpc import Procedure
from webcompy.worker import WebWorker, run_worker

@dataclass
class _BytesReq:
    data: bytes

@dataclass
class _BytesRes:
    result: bytes

reverse_proc = Procedure("reverse_upper", _BytesReq, _BytesRes)
worker = WebWorker("compute")

@worker.bind(reverse_proc)
def _reverse_upper(req: _BytesReq) -> _BytesRes:
    return _BytesRes(result=req.data[::-1].upper())

run_worker(worker)
"""

_MPY_MAIN_SCRIPT = """
import asyncio
import json
import os
import js

async def _stage_mpy_files():
    cfg_el = js.document.getElementById("wcp-mpy-files")
    file_map = json.loads(str(cfg_el.textContent))
    for d in ("/webcompy", "/webcompy/_mpy_renderer"):
        try:
            os.mkdir(d)
        except OSError:
            pass
    for src_url, dst_rel in file_map.items():
        path = dst_rel[1:] if dst_rel.startswith("./") else ("/" + dst_rel if not dst_rel.startswith("/") else dst_rel)
        resp = await js.fetch(src_url)
        if not resp.ok:
            raise RuntimeError("Fetch failed for " + str(src_url) + ": " + str(resp.status))
        txt = await resp.text()
        with open(path, "w") as fp:
            fp.write(str(txt))

async def _run_probe():
    report = {}
    try:
        await _stage_mpy_files()
        from webcompy._mpy_renderer._gate import JsError, JsGate, is_js_nullish
        from webcompy._mpy_renderer._patch import PatchApplier
        from webcompy._mpy_renderer.boot import boot_hybrid_main

        gate = JsGate()
        undef_is_truthy = bool(js.undefined) is True
        nullish_undef = is_js_nullish(js.undefined) is True
        nullish_none = is_js_nullish(None) is True
        empty_not_nullish = is_js_nullish("") is False

        doc = js.document
        probe_el = gate.safe_call(doc, "createElement", ("div",))
        raw_children = gate.safe_get(doc.body, "childNodes")
        body_child_len = gate.js_length(raw_children)

        caught_errors = 0
        err_names = []
        for _idx in range(50):
            try:
                gate.safe_call(probe_el, "setAttribute", ("<bad>", "1"))
            except JsError as exc:
                caught_errors += 1
                if exc.name not in err_names:
                    err_names.append(exc.name)
        await asyncio.sleep(0)

        report["gate"] = {
            "undef_is_truthy": undef_is_truthy,
            "nullish_undef": nullish_undef,
            "nullish_none": nullish_none,
            "empty_not_nullish": empty_not_nullish,
            "body_child_len": body_child_len,
            "caught_errors": caught_errors,
            "err_names": err_names,
        }

        async def _drive_phase1():
            await asyncio.sleep(0)
            nav_btn = doc.getElementById("nav-btn")
            inc_btn = doc.getElementById("inc-btn")
            panel_box = doc.getElementById("panel-box")
            nav_ev = js.MouseEvent.new("click", gate.to_js_json({"bubbles": True, "cancelable": True}))
            gate.safe_call(nav_btn, "dispatchEvent", (nav_ev,))
            open_attr = gate.safe_call(panel_box, "getAttribute", ("data-open",))
            inc_ev1 = js.MouseEvent.new("click", gate.to_js_json({"bubbles": True, "cancelable": True}))
            inc_ev2 = js.MouseEvent.new("click", gate.to_js_json({"bubbles": True, "cancelable": True}))
            gate.safe_call(inc_btn, "dispatchEvent", (inc_ev1,))
            gate.safe_call(inc_btn, "dispatchEvent", (inc_ev2,))
            report["phase1_open_attr"] = None if is_js_nullish(open_attr) else str(open_attr)

        t0 = float(js.performance.now())
        phase1_driver = asyncio.create_task(_drive_phase1())
        runtime = await boot_hybrid_main(mount_selector="#wcp-mpy-probe-app")
        await phase1_driver
        phase1_ms = float(js.performance.now()) - t0
        report["phase1_ms"] = phase1_ms

        orig_apply = PatchApplier.apply_batch
        batch_durations = []

        def _timed_apply(self_applier, batch_id, jsonl):
            start_ms = float(js.performance.now())
            applied = orig_apply(self_applier, batch_id, jsonl)
            elapsed_ms = float(js.performance.now()) - start_ms
            batch_durations.append([batch_id, applied, elapsed_ms])
            return applied

        runtime.applier.apply_batch = lambda bid, text: _timed_apply(runtime.applier, bid, text)

        await runtime.hydrated_event.wait()
        for _tick in range(100):
            count_text = str(doc.getElementById("count-out").textContent)
            if count_text == "2" and is_js_nullish(doc.getElementById("webcompy-loading")):
                break
            await asyncio.sleep(0.05)

        report["count_after_replay"] = str(doc.getElementById("count-out").textContent)
        report["loading_removed"] = is_js_nullish(doc.getElementById("webcompy-loading"))

        checks_btn = doc.getElementById("checks-btn")
        chk_ev = js.MouseEvent.new("click", gate.to_js_json({"bubbles": True, "cancelable": True}))
        gate.safe_call(checks_btn, "dispatchEvent", (chk_ev,))

        for _tick in range(300):
            p2p_text = str(doc.getElementById("p2p-out").textContent)
            err_text = str(doc.getElementById("err-out").textContent)
            if p2p_text != "pending" and err_text != "pending":
                break
            await asyncio.sleep(0.05)

        s1_el = doc.getElementById("safe-link")
        bulk_list = doc.getElementById("bulk-list")
        bad_scripts = doc.querySelectorAll("#wcp-mpy-probe-app script")
        report["s1_text"] = str(s1_el.textContent)
        report["s1_onclick"] = None if is_js_nullish(gate.safe_call(s1_el, "getAttribute", ("onclick",))) else str(gate.safe_call(s1_el, "getAttribute", ("onclick",)))
        report["s1_href"] = str(gate.safe_call(s1_el, "getAttribute", ("href",)))
        report["bad_script_count"] = gate.js_length(bad_scripts)
        report["bulk_li_count"] = gate.js_length(gate.safe_get(bulk_list, "childNodes"))
        report["p2p_text"] = str(doc.getElementById("p2p-out").textContent)
        report["err_text"] = str(doc.getElementById("err-out").textContent)
        report["batch_durations"] = batch_durations
        report["rpc_relay_count"] = runtime.broker.rpc_relay_count
        report["worker_errors"] = runtime.worker_errors
        report["global_errors"] = runtime.global_errors
        runtime.dispose()
    except Exception as exc:
        import io
        import sys
        buf = io.StringIO()
        if hasattr(sys, "print_exception"):
            sys.print_exception(exc, buf)
            report["fatal"] = buf.getvalue()
        else:
            report["fatal"] = repr(exc)

    js.window.__wcp_mpy_probe_done(json.dumps(report))

await _run_probe()
"""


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


async def test_probe_micropython_renderer_non_coi_end_to_end(app: Any) -> None:
    import js
    from pyodide.ffi import to_js
    from pyscript import ffi

    from webcompy._mpy_renderer._sources import MPY_RENDERER_MODULES

    assert not bool(getattr(js, "crossOriginIsolated", False)), (
        "Expected non-COI test harness environment (crossOriginIsolated == False)"
    )

    origin = str(js.location.origin).rstrip("/")
    worker_cfg = _build_worker_config(js)

    blob_app = js.Blob.new([_APP_WORKER_SCRIPT], to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries))
    blob_cmp = js.Blob.new(
        [_COMPUTE_WORKER_SCRIPT], to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries)
    )
    blob_init = js.Blob.new(
        ['"""Isolated package stub for MicroPython main thread."""\n'],
        to_js({"type": "text/python"}, dict_converter=js.Object.fromEntries),
    )
    app_worker_url = str(js.URL.createObjectURL(blob_app))
    cmp_worker_url = str(js.URL.createObjectURL(blob_cmp))
    stub_init_url = str(js.URL.createObjectURL(blob_init))

    mpy_files: dict[str, str] = {stub_init_url: "./webcompy/__init__.py"}
    mpy_files[f"{origin}/_webcompy-test/files/webcompy/webcompy/_mpy_renderer/__init__.py"] = (
        "./webcompy/_mpy_renderer/__init__.py"
    )
    for mod_name in MPY_RENDERER_MODULES:
        mpy_files[f"{origin}/_webcompy-test/files/webcompy/webcompy/_mpy_renderer/{mod_name}"] = (
            f"./webcompy/_mpy_renderer/{mod_name}"
        )

    manifest_json = json.dumps(
        {
            "v": 1,
            "app_worker": {"script": app_worker_url, "config": worker_cfg, "selector": "#wcp-mpy-probe-app"},
            "loading": {"stages": True, "timeout_seconds": 0, "fade_out_ms": 0},
            "states": [["menu", False]],
            "bindings": [{"node_id": "panel-box", "state": "menu", "kind": "bool_attr", "target": "data-open"}],
            "listeners": [
                {"node_id": "nav-btn", "event": "click", "mode": "local", "action": ["toggle", "menu"]},
                {"node_id": "inc-btn", "event": "click", "mode": "replay"},
            ],
        }
    )

    console_before = (
        len(list(js.window.__webcompy_test_console__)) if hasattr(js.window, "__webcompy_test_console__") else 0
    )

    loop = asyncio.get_running_loop()
    done_fut: asyncio.Future[str] = loop.create_future()

    def _on_done(raw_json: str) -> None:
        if not done_fut.done():
            done_fut.set_result(str(raw_json))

    done_proxy = ffi.create_proxy(_on_done)
    js.window.__wcp_mpy_probe_done = done_proxy

    created_nodes: list[Any] = []
    existing_workers_meta = js.document.querySelector('meta[name="webcompy-workers"]')
    original_workers_meta_content: str | None = None
    if existing_workers_meta is not None and not ffi.is_none(existing_workers_meta):
        raw_workers_meta = existing_workers_meta.getAttribute("content") or "{}"
        original_workers_meta_content = str(raw_workers_meta)
        merged_workers_meta = dict(json.loads(original_workers_meta_content))
        merged_workers_meta["compute"] = cmp_worker_url
        existing_workers_meta.setAttribute("content", json.dumps(merged_workers_meta))
    else:
        meta_workers = js.document.createElement("meta")
        meta_workers.setAttribute("name", "webcompy-workers")
        meta_workers.setAttribute("content", json.dumps({"compute": cmp_worker_url}))
        js.document.head.appendChild(meta_workers)
        created_nodes.append(meta_workers)

    meta_cfgs = js.document.createElement("meta")
    meta_cfgs.setAttribute("name", "webcompy-worker-configs")
    meta_cfgs.setAttribute("content", json.dumps({"compute": worker_cfg}))
    js.document.head.appendChild(meta_cfgs)
    created_nodes.append(meta_cfgs)

    mount_el = js.document.createElement("div")
    mount_el.id = "wcp-mpy-probe-app"
    mount_el.style.display = "none"
    mount_el.innerHTML = (
        '<probe-root webcompy-component="ProbeRoot">'
        '<div data-wc-id="root-box">'
        '<button id="nav-btn" data-wc-id="nav-btn" type="button">Menu</button>'
        '<div id="panel-box" data-wc-id="panel-box">Panel</div>'
        '<button id="inc-btn" data-wc-id="inc-btn" type="button">Inc</button>'
        '<span id="count-out" data-wc-id="count-out">0</span>'
        '<a id="safe-link" data-wc-id="safe-link" href="/ok">Initial</a>'
        '<button id="checks-btn" data-wc-id="checks-btn" type="button">Checks</button>'
        '<span id="p2p-out" data-wc-id="p2p-out">pending</span>'
        '<span id="err-out" data-wc-id="err-out">pending</span>'
        '<ul id="bulk-list" data-wc-id="bulk-list"></ul>'
        "</div>"
        "</probe-root>"
    )
    js.document.body.appendChild(mount_el)
    created_nodes.append(mount_el)

    loading_el = js.document.createElement("div")
    loading_el.id = "webcompy-loading"
    loading_el.setAttribute("data-wc-fade", "0")
    loading_el.style.display = "none"
    loading_el.innerHTML = (
        '<span data-wc-status="">Loading...</span><div data-wc-bar=""></div>'
        '<div data-wc-timeout="" hidden=""><button data-wc-reload="">Reload</button></div>'
    )
    js.document.body.appendChild(loading_el)
    created_nodes.append(loading_el)

    manifest_el = js.document.createElement("script")
    manifest_el.id = "wc-manifest"
    manifest_el.type = "application/json"
    manifest_el.textContent = manifest_json
    js.document.body.appendChild(manifest_el)
    created_nodes.append(manifest_el)

    files_el = js.document.createElement("script")
    files_el.id = "wcp-mpy-files"
    files_el.type = "application/json"
    files_el.textContent = json.dumps(mpy_files)
    js.document.body.appendChild(files_el)
    created_nodes.append(files_el)

    js.document.body.classList.add("wc-booting")

    mpy_el = js.document.createElement("script")
    mpy_el.type = "mpy"
    mpy_el.setAttribute("async", "")
    mpy_el.setAttribute("config", json.dumps({"files": mpy_files}))
    mpy_el.textContent = _MPY_MAIN_SCRIPT
    js.document.body.appendChild(mpy_el)
    created_nodes.append(mpy_el)

    try:
        raw_report = await asyncio.wait_for(done_fut, timeout=90.0)
        report = json.loads(raw_report)
        assert "fatal" not in report, f"MicroPython probe threw fatal error: {report.get('fatal')}"

        gate_res = report["gate"]
        assert gate_res == {
            "undef_is_truthy": True,
            "nullish_undef": True,
            "nullish_none": True,
            "empty_not_nullish": True,
            "body_child_len": gate_res["body_child_len"],
            "caught_errors": 50,
            "err_names": ["InvalidCharacterError"],
        }, f"Unexpected gate_res={gate_res!r}, full report={report!r}"
        assert gate_res["body_child_len"] >= 3

        assert report["phase1_open_attr"] == ""
        assert report["count_after_replay"] == "2"
        assert report["loading_removed"] is True
        assert report["s1_text"] == "Safe text"
        assert report["s1_onclick"] is None
        assert report["s1_href"] == "/ok"
        assert report["bad_script_count"] == 0
        assert report["bulk_li_count"] == 125
        assert report["p2p_text"] == "P2P-YPM-OLLEH"
        assert report["err_text"] == "4:SecurityError"
        assert report["rpc_relay_count"] == 0
        assert report["worker_errors"] == []
        assert report["global_errors"] == []

        bulk_entries = [b for b in report["batch_durations"] if b[0] == 9002]
        assert len(bulk_entries) == 1
        assert bulk_entries[0][1] == 500
        assert bulk_entries[0][2] < 100.0, f"500-op batch took too long: {bulk_entries[0][2]} ms"

        if hasattr(js.window, "__webcompy_test_console__"):
            new_console_errors = [
                str(getattr(entry, "text", entry))
                for entry in list(js.window.__webcompy_test_console__)[console_before:]
            ]
            assert new_console_errors == []
    finally:
        with contextlib.suppress(Exception):
            del js.window.__wcp_mpy_probe_done
        with contextlib.suppress(Exception):
            done_proxy.destroy()
        if existing_workers_meta is not None and original_workers_meta_content is not None:
            with contextlib.suppress(Exception):
                existing_workers_meta.setAttribute("content", original_workers_meta_content)
        for node in created_nodes:
            with contextlib.suppress(Exception):
                node.remove()
        leftover_loading = js.document.getElementById("webcompy-loading")
        if leftover_loading is not None and not ffi.is_none(leftover_loading):
            with contextlib.suppress(Exception):
                leftover_loading.remove()
        for cls_name in ("wc-booting", "wc-waking", "wc-dormant", "wc-ready"):
            with contextlib.suppress(Exception):
                js.document.body.classList.remove(cls_name)
        for url in (app_worker_url, cmp_worker_url, stub_init_url):
            with contextlib.suppress(Exception):
                js.URL.revokeObjectURL(url)
