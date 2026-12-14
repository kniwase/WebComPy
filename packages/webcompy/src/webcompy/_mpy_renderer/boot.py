"""MicroPython hybrid main-thread bootstrap orchestrating Phase 1, App Worker, and Phase 2."""

import asyncio
import json

from webcompy._mpy_renderer._broker import (
    MainThreadWorkerBroker,
    _create_message_channel,
    _resolve_absolute_href,
    _safe_close_port,
    await_js_promise,
    resolve_worker_config,
)
from webcompy._mpy_renderer._gate import JsError, JsGate, is_js_nullish
from webcompy._mpy_renderer._loading import LoadingController
from webcompy._mpy_renderer._patch import PatchApplier
from webcompy._mpy_renderer._phase1 import (
    Phase1ManifestRuntime,
    build_plan_beta_snapshot,
    read_wc_manifest,
)


def _read_location_info(gate: JsGate, win: object, js_mod: object) -> dict:
    loc = gate.safe_get(win, "location")
    pathname = "/"
    search = ""
    hash_str = ""
    origin = ""
    href = ""
    if not is_js_nullish(loc, js_mod):
        raw_path = gate.safe_get(loc, "pathname")
        raw_search = gate.safe_get(loc, "search")
        raw_hash = gate.safe_get(loc, "hash")
        raw_origin = gate.safe_get(loc, "origin")
        raw_href = gate.safe_get(loc, "href")
        if not is_js_nullish(raw_path, js_mod) and str(raw_path):
            pathname = str(raw_path)
        if not is_js_nullish(raw_search, js_mod):
            search = str(raw_search)
        if not is_js_nullish(raw_hash, js_mod):
            hash_str = str(raw_hash)
        if not is_js_nullish(raw_origin, js_mod):
            origin = str(raw_origin)
        if not is_js_nullish(raw_href, js_mod):
            href = str(raw_href)

    state = None
    hist = gate.safe_get(win, "history")
    if not is_js_nullish(hist, js_mod):
        raw_state = gate.safe_get(hist, "state")
        decoded = gate.to_py_json(raw_state)
        if isinstance(decoded, dict):
            state = decoded

    return {
        "pathname": pathname,
        "search": search,
        "hash": hash_str,
        "origin": origin,
        "href": href,
        "state": state,
    }


def _safe_str_attr(gate: JsGate, obj: object, prop: str, default: str = "") -> str:
    val = gate.safe_get(obj, prop)
    if is_js_nullish(val, gate.js_mod):
        return default
    return str(val)


def _close_handle(gate: JsGate, handle: object, is_worker: bool = False) -> None:
    if handle is None:
        return
    try:
        if is_worker:
            gate.safe_set(handle, "onerror", None)
            gate.safe_call(handle, "terminate", ())
        else:
            gate.safe_set(handle, "onmessage", None)
            gate.safe_call(handle, "close", ())
    except Exception:
        return


def _read_storage_area(gate: JsGate, win: object, js_m: object, prop_name: str) -> tuple:
    data = {}
    try:
        store = gate.safe_get(win, prop_name)
        if is_js_nullish(store, js_m):
            return data, True
        length = gate.js_length(store)
        for idx in range(length):
            raw_k = gate.safe_call(store, "key", (idx,))
            if is_js_nullish(raw_k, js_m):
                continue
            key = str(raw_k)
            raw_v = gate.safe_call(store, "getItem", (key,))
            if not is_js_nullish(raw_v, js_m):
                data[key] = str(raw_v)
        return data, False
    except Exception:
        return {}, True


def _read_mql(gate: JsGate, win: object, js_m: object, query: str) -> tuple:
    try:
        mql = gate.safe_call(win, "matchMedia", (query,))
        if is_js_nullish(mql, js_m):
            return False, None
        matches = bool(gate.safe_get(mql, "matches"))
        return matches, mql
    except Exception:
        return False, None


def _read_scroll_pair(gate: JsGate, win: object, js_m: object) -> list:
    try:
        raw_x = gate.safe_get(win, "scrollX")
        raw_y = gate.safe_get(win, "scrollY")
        x = 0 if is_js_nullish(raw_x, js_m) else int(raw_x)  # type: ignore[arg-type]
        y = 0 if is_js_nullish(raw_y, js_m) else int(raw_y)  # type: ignore[arg-type]
        return [x, y]
    except Exception:
        return [0, 0]


def _query_computed_style(gate: JsGate, win: object, js_m: object, node: object) -> dict:
    props = (
        "display",
        "transition-duration",
        "transition-delay",
        "animation-duration",
        "animation-delay",
        "animation-iteration-count",
    )
    out = {}
    try:
        cs = gate.safe_call(win, "getComputedStyle", (node,))
        if is_js_nullish(cs, js_m):
            return out
        for name in props:
            try:
                raw = gate.safe_call(cs, "getPropertyValue", (name,))
                if not is_js_nullish(raw, js_m):
                    out[name] = str(raw)
            except Exception:
                out[name] = ""
        return out
    except Exception:
        return out


def _query_bounding_rect(gate: JsGate, js_m: object, node: object) -> object:
    try:
        rect = gate.safe_call(node, "getBoundingClientRect", ())
        if is_js_nullish(rect, js_m):
            return None
        out = {}
        for field in ("x", "y", "width", "height", "top", "right", "bottom", "left"):
            raw = gate.safe_get(rect, field)
            out[field] = 0.0 if is_js_nullish(raw, js_m) else float(raw)  # type: ignore[arg-type]
        return out
    except Exception:
        return None


class HybridMainRuntime:
    """Running main-thread coordinator bridging Phase 1, Phase 2, and Compute Workers.

    Args:
        gate: Active :class:`JsGate` boundary instance.
        loading: Active :class:`LoadingController`.
        manifest_runtime: Phase 1 :class:`Phase1ManifestRuntime`.
        applier: Phase 2 :class:`PatchApplier`.
        broker: Active :class:`MainThreadWorkerBroker`.

    """

    def __init__(
        self,
        gate: JsGate,
        loading: LoadingController,
        manifest_runtime: Phase1ManifestRuntime,
        applier: PatchApplier,
        broker: MainThreadWorkerBroker,
    ) -> None:
        self.gate = gate
        self.loading = loading
        self.manifest_runtime = manifest_runtime
        self.applier = applier
        self.broker = broker
        self.hydrated_event = asyncio.Event()
        self.worker_errors = []
        self.global_errors = []
        self._app_worker: object = None
        self._app_port: object = None
        self._proxies = []
        self._popstate_proxy: object = None
        self._err_cleanup: object = None
        self._complete_task: object = None
        self._peer_tasks = []
        self._storage_proxy: object = None
        self._oneshot_proxies = []
        self._cleanups = []
        self._disposed = False

    def dispose(self) -> None:
        """Stop listeners, tear down App and Compute workers, and clean up proxies."""
        if self._disposed:
            return
        self._disposed = True
        if isinstance(self._complete_task, asyncio.Task) and not self._complete_task.done():
            self._complete_task.cancel()
        for task in self._peer_tasks:
            if not task.done():
                task.cancel()
        self._peer_tasks.clear()
        self.manifest_runtime.detach_all()
        self.applier.dispose()
        self.loading.dispose()
        self.broker.dispose()
        if self._popstate_proxy is not None:
            self._detach_popstate(self._popstate_proxy)
            self._popstate_proxy = None
        if self._storage_proxy is not None:
            self._detach_target_listener(self.gate.window, "storage", self._storage_proxy)
            self._storage_proxy = None
        for cleanup_fn in self._cleanups:
            try:
                cleanup_fn()
            except Exception:
                continue
        self._cleanups.clear()
        for proxy in list(self._oneshot_proxies):
            self.gate.destroy_proxy(proxy)
        self._oneshot_proxies.clear()
        _close_handle(self.gate, self._app_port, is_worker=False)
        _close_handle(self.gate, self._app_worker, is_worker=True)
        self._app_port = None
        self._app_worker = None
        for proxy in self._proxies:
            self.gate.destroy_proxy(proxy)
        self._proxies.clear()
        if callable(self._err_cleanup):
            self._err_cleanup()
            self._err_cleanup = None

    def _detach_target_listener(self, target: object, ev_name: str, proxy: object) -> None:
        try:
            self.gate.safe_call(target, "removeEventListener", (ev_name, proxy))
        except Exception:
            self.gate.destroy_proxy(proxy)
            return
        self.gate.destroy_proxy(proxy)

    def _detach_popstate(self, proxy: object) -> None:
        self._detach_target_listener(self.gate.window, "popstate", proxy)


async def _connect_app_worker(
    runtime: HybridMainRuntime,
    gate: JsGate,
    doc: object,
    win: object,
    loading: LoadingController,
    broker: MainThreadWorkerBroker,
    app_port_holder: list,
    app_msg_proxy: object,
    ready_event: asyncio.Event,
    err_holder: list,
    script_url_raw: str,
    req_cfg: object,
    base_app_cfg: object,
) -> None:
    js_m = gate.js_mod
    resolved_url = _resolve_absolute_href(gate, js_m, win, script_url_raw)
    merged_cfg = resolve_worker_config(
        doc,
        win,
        gate,
        "__app__",
        req_cfg,
        inherit_config=True,
        base_override=base_app_cfg,
    )
    ch = _create_message_channel(gate, js_m, win)
    port1 = gate.safe_get(ch, "port1")
    port2 = gate.safe_get(ch, "port2")
    port2_transferred = [False]
    app_port_holder[0] = port1
    runtime._app_port = port1

    try:
        gate.safe_set(port1, "onmessage", app_msg_proxy)
        gate.safe_call(port1, "start", ())

        def _on_app_err(event: object) -> None:
            msg = None
            try:
                raw_msg = gate.safe_get(event, "message")
                if not is_js_nullish(raw_msg, js_m):
                    msg = str(raw_msg)
            except Exception:
                msg = None
            err_str = msg if msg is not None else str(event)
            runtime.worker_errors.append(err_str)
            err_holder[0] = err_str
            ready_event.set()

        app_err_proxy = gate.create_proxy(_on_app_err)
        runtime._proxies.append(app_err_proxy)

        loading.set_stage("runtime_download")
        fetch_fn = getattr(win, "fetch", None)
        if callable(fetch_fn):
            resp_promise = gate.safe_call(win, "fetch", (resolved_url,))
            resp = await await_js_promise(gate, resp_promise)
            raw_ok = gate.safe_get(resp, "ok")
            if not is_js_nullish(raw_ok, js_m) and not bool(raw_ok):
                raw_status = gate.safe_get(resp, "status")
                status_str = "" if is_js_nullish(raw_status, js_m) else str(raw_status)
                raise RuntimeError(f"Failed to load App Worker script (HTTP {status_str})")
        app_worker = broker.spawn_raw_worker(resolved_url, merged_cfg)
        runtime._app_worker = app_worker
        gate.safe_set(app_worker, "onerror", app_err_proxy)

        ready_promise = gate.safe_get(app_worker, "ready")
        await await_js_promise(gate, ready_promise)
        if err_holder[0] is not None:
            raise RuntimeError(str(err_holder[0]))

        loading.set_stage("runtime_ready")
        gate.post_message(app_worker, {"type": "wc_init", "name": "__app__"}, (port2,))
        port2_transferred[0] = True
        await ready_event.wait()
        if err_holder[0] is not None:
            raise RuntimeError(str(err_holder[0]))
    except Exception as exc:
        if not port2_transferred[0]:
            _safe_close_port(gate, port2)
        loading.show_error(str(exc))
        runtime.dispose()
        raise


async def boot_hybrid_main(
    app_worker_script: object = None,
    app_worker_config: object = None,
    mount_selector: str = "#webcompy-app",
    js_mod: object = None,
    pyscript_mod: object = None,
    worker_factory: object = None,
    app_port: object = None,
    clock_fn: object = None,
) -> HybridMainRuntime:
    """Boot the MicroPython Phase 1 renderer and connect the Pyodide App Worker.

    Performs immediate DOM snapshotting and ``wc-manifest`` binding activation,
    starts the Python loading controller, spawns (or attaches) the Pyodide App
    Worker, transfers the ``boot_app`` payload, applies Phase 2 JSONL patch
    batches, replays pre-hydration events upon ``hydrated``, forwards ``popstate``
    navigations, and handles ``wc_peer_*`` broker requests.

    Args:
        app_worker_script: Optional explicit App Worker script URL overriding manifest.
        app_worker_config: Optional App Worker config dictionary overriding manifest.
        mount_selector: Root mount selector string (default ``"#webcompy-app"``).
        js_mod: Optional ``js`` namespace override for testing.
        pyscript_mod: Optional ``pyscript`` namespace override for testing.
        worker_factory: Optional worker spawn factory override for testing.
        app_port: Optional pre-connected App Worker control ``MessagePort``
            (skips spawning ``app_worker_script`` when provided).
        clock_fn: Optional monotonic clock passed to :class:`LoadingController`.

    Returns:
        Active :class:`HybridMainRuntime` managing Phase 1, Phase 2, and workers.

    Raises:
        JsError: If posting the initial ``boot_app`` snapshot via the JS gate fails.
        RuntimeError: If neither ``app_port`` nor an App Worker script URL is
            configured in arguments or ``#wc-manifest``.

    """
    gate = JsGate(js_mod=js_mod, pyscript_mod=pyscript_mod)
    js_m = gate.js_mod
    win = gate.window
    doc = gate.safe_get(win, "document")
    if is_js_nullish(doc, js_m):
        doc = getattr(js_m, "document", None)

    manifest = read_wc_manifest(doc, gate)
    manifest_dict = manifest if isinstance(manifest, dict) else {}
    raw_app_spec = manifest_dict.get("app_worker")
    app_spec: dict = raw_app_spec if isinstance(raw_app_spec, dict) else {}
    raw_loading_cfg = manifest_dict.get("loading")
    loading_cfg: dict = raw_loading_cfg if isinstance(raw_loading_cfg, dict) else {}
    effective_selector = str(app_spec.get("selector", "") or loading_cfg.get("selector", "") or mount_selector)

    merged_loading_cfg = {}
    merged_loading_cfg.update(loading_cfg)
    merged_loading_cfg["selector"] = effective_selector
    loading = LoadingController(
        doc,
        gate,
        config=merged_loading_cfg,
        clock_fn=clock_fn,
    )
    loading.start()

    snap_info = build_plan_beta_snapshot(doc, mount_selector=effective_selector, gate=gate, js_mod=js_m, win=win)
    manifest_rt = Phase1ManifestRuntime(doc, gate, snap_info["nodes"], manifest=manifest_dict)
    manifest_rt.start()

    base_app_cfg = (
        app_worker_config
        if isinstance(app_worker_config, dict)
        else (app_spec.get("config") if isinstance(app_spec.get("config"), dict) else None)
    )
    broker = MainThreadWorkerBroker(doc, win, gate, worker_factory=worker_factory, base_config=base_app_cfg)

    app_port_holder: list = [app_port]

    def _send_to_app(payload: dict, transfer: object = None) -> None:
        port = app_port_holder[0]
        if port is not None:
            gate.post_message(port, payload, transfer)

    local_data, local_unavail = _read_storage_area(gate, win, js_m, "localStorage")
    session_data, session_unavail = _read_storage_area(gate, win, js_m, "sessionStorage")
    dark_match, dark_mql = _read_mql(gate, win, js_m, "(prefers-color-scheme: dark)")
    reduced_match, reduced_mql = _read_mql(gate, win, js_m, "(prefers-reduced-motion: reduce)")
    media_state = {"prefers_dark": dark_match, "prefers_reduced_motion": reduced_match}
    defined_ce = gate.get_defined_custom_elements(doc)

    def _get_scroll() -> list:
        return _read_scroll_pair(gate, win, js_m)

    def _post_with_files(msg: dict, raw_files: object) -> None:
        port = app_port_holder[0]
        if port is not None:
            gate.post_message_with_files(port, msg, raw_files)

    applier = PatchApplier(
        snap_info["nodes"],
        doc,
        win,
        gate,
        _send_to_app,
        children_ids=snap_info["children_ids"],
        parent_of=snap_info["parent_of"],
        inert_ids=snap_info["inert_ids"],
        scroll_getter=_get_scroll,
        post_with_files=_post_with_files,
    )
    runtime = HybridMainRuntime(gate, loading, manifest_rt, applier, broker)
    runtime._err_cleanup = gate.install_global_error_hooks(
        lambda kind, msg: runtime.global_errors.append((kind, msg)),
    )

    ready_event = asyncio.Event()
    err_holder: list = [None]

    def _on_storage_event(ev: object) -> None:
        if runtime._disposed:
            return
        try:
            area_obj = gate.safe_get(ev, "storageArea")
            if not is_js_nullish(area_obj, js_m):
                local_store = gate.safe_get(win, "localStorage")
                if not is_js_nullish(local_store, js_m) and not gate.same_js(area_obj, local_store):
                    return
            raw_key = gate.safe_get(ev, "key")
            raw_val = gate.safe_get(ev, "newValue")
            key_out = None if is_js_nullish(raw_key, js_m) else str(raw_key)
            val_out = None if is_js_nullish(raw_val, js_m) else str(raw_val)
            _send_to_app(
                {
                    "type": "storage_ev",
                    "area": "local",
                    "key": key_out,
                    "new_value": val_out,
                }
            )
        except Exception:
            return

    def _schedule_raf2(req_id: int) -> None:
        try:
            raf_fn = gate.safe_get(win, "requestAnimationFrame")
        except Exception:
            raf_fn = None
        if is_js_nullish(raf_fn, js_m):
            _send_to_app({"type": "raf2_done", "req_id": req_id})
            return

        p1_holder: list = [None]
        p2_holder: list = [None]

        def _frame2(_ts: object = None) -> None:
            p2 = p2_holder[0]
            if p2 is not None and p2 in runtime._oneshot_proxies:
                runtime._oneshot_proxies.remove(p2)
            if p2 is not None:
                gate.destroy_proxy(p2)
                p2_holder[0] = None
            if not runtime._disposed:
                _send_to_app({"type": "raf2_done", "req_id": req_id})

        def _frame1(_ts: object = None) -> None:
            p1 = p1_holder[0]
            if p1 is not None and p1 in runtime._oneshot_proxies:
                runtime._oneshot_proxies.remove(p1)
            if p1 is not None:
                gate.destroy_proxy(p1)
                p1_holder[0] = None
            if runtime._disposed:
                return
            p2 = gate.create_proxy(_frame2)
            p2_holder[0] = p2
            runtime._oneshot_proxies.append(p2)
            gate.safe_call(win, "requestAnimationFrame", (p2,))

        p1 = gate.create_proxy(_frame1)
        p1_holder[0] = p1
        runtime._oneshot_proxies.append(p1)
        gate.safe_call(win, "requestAnimationFrame", (p1,))

    def _handle_clipboard_write(req_id: int, text: str) -> None:
        clip_holder: list = [None]

        def _on_clip(ok: object, err: object = None) -> None:
            p = clip_holder[0]
            if p is not None and p in runtime._oneshot_proxies:
                runtime._oneshot_proxies.remove(p)
            if p is not None:
                gate.destroy_proxy(p)
                clip_holder[0] = None
            if runtime._disposed:
                return
            _send_to_app(
                {
                    "type": "clipboard_ack",
                    "req_id": req_id,
                    "ok": bool(ok),
                    "error": None if is_js_nullish(err, js_m) else str(err),
                }
            )

        clip_proxy = gate.create_proxy(_on_clip)
        clip_holder[0] = clip_proxy
        runtime._oneshot_proxies.append(clip_proxy)
        try:
            gate.write_clipboard(text, clip_proxy)
        except Exception as exc:
            _on_clip(False, str(exc))

    def _on_app_msg(event: object) -> None:
        if runtime._disposed:
            return
        raw_data = gate.safe_get(event, "data")
        if is_js_nullish(raw_data, js_m):
            return
        if isinstance(raw_data, dict):
            raw_type = raw_data.get("type")
        else:
            try:
                raw_type = gate.safe_get(raw_data, "type")
            except Exception:
                raw_type = None
        if not is_js_nullish(raw_type, js_m) and str(raw_type) == "download":
            raw_buf = raw_data.get("buffer") if isinstance(raw_data, dict) else gate.safe_get(raw_data, "buffer")
            raw_fn = raw_data.get("filename") if isinstance(raw_data, dict) else gate.safe_get(raw_data, "filename")
            raw_mt = raw_data.get("mime_type") if isinstance(raw_data, dict) else gate.safe_get(raw_data, "mime_type")
            fn_str = "download" if is_js_nullish(raw_fn, js_m) else str(raw_fn)
            mt_str = "application/octet-stream" if is_js_nullish(raw_mt, js_m) else str(raw_mt)
            gate.trigger_download(raw_buf, fn_str, mt_str)
            return
        data = gate.to_py_json(raw_data)
        if not isinstance(data, dict):
            return
        msg_type = data.get("type")
        if msg_type == "__webcompy_ready__":
            ready_event.set()
            return
        if msg_type == "patch":
            loading.record_activity()
            batch_id = int(data.get("batch_id", 0))
            jsonl = str(data.get("jsonl", "") or "")
            applier.apply_batch(batch_id, jsonl)
            return
        if msg_type == "hydrated":
            manifest_rt.detach_all()
            queued = manifest_rt.drain_replay_queue()
            applier.replay_events(queued)
            runtime.hydrated_event.set()
            runtime._complete_task = asyncio.create_task(loading.complete())
            return
        if msg_type == "storage_listen":
            enabled = bool(data.get("enabled", False))
            if enabled and runtime._storage_proxy is None:
                st_proxy = gate.create_proxy(_on_storage_event)
                runtime._storage_proxy = st_proxy
                gate.safe_call(win, "addEventListener", ("storage", st_proxy))
            elif not enabled and runtime._storage_proxy is not None:
                runtime._detach_target_listener(win, "storage", runtime._storage_proxy)
                runtime._storage_proxy = None
            return
        if msg_type == "raf2":
            _schedule_raf2(int(data.get("req_id", 0)))
            return
        if msg_type == "q_style":
            req_id = int(data.get("req_id", 0))
            nid = str(data.get("nid", ""))
            node = snap_info["nodes"].get(nid)
            style_dict = _query_computed_style(gate, win, js_m, node) if node is not None else {}
            _send_to_app({"type": "q_style_res", "req_id": req_id, "style": style_dict})
            return
        if msg_type == "q_rect":
            req_id = int(data.get("req_id", 0))
            nid = str(data.get("nid", ""))
            node = snap_info["nodes"].get(nid)
            rect_dict = _query_bounding_rect(gate, js_m, node) if node is not None else None
            _send_to_app({"type": "q_rect_res", "req_id": req_id, "rect": rect_dict})
            return
        if msg_type == "clipboard_write":
            _handle_clipboard_write(int(data.get("req_id", 0)), str(data.get("text", "") or ""))
            return
        if msg_type == "worker_error":
            err_text = str(data.get("error", "App worker error"))
            runtime.worker_errors.append(err_text)
            err_holder[0] = err_text
            try:
                console = getattr(js_m, "console", None)
                if not is_js_nullish(console, js_m):
                    gate.safe_call(console, "error", (err_text,))
            except Exception:
                console = None
            if not runtime.hydrated_event.is_set():
                loading.show_error(err_text)
            ready_event.set()
            return
        if msg_type == "wc_peer_request":
            runtime._peer_tasks = [t for t in runtime._peer_tasks if not t.done()]
            task = asyncio.create_task(
                broker.handle_peer_request("__app__", "__app__", _send_to_app, data),
            )
            runtime._peer_tasks.append(task)
            return
        if msg_type == "wc_peer_release":
            raw_lease = data.get("lease_id")
            if isinstance(raw_lease, str) and raw_lease:
                broker.handle_peer_release(raw_lease)

    app_msg_proxy = gate.create_proxy(_on_app_msg)
    runtime._proxies.append(app_msg_proxy)

    if app_port is None:
        script_val = (
            app_worker_script if isinstance(app_worker_script, str) and app_worker_script else app_spec.get("script")
        )
        if not isinstance(script_val, str) or not script_val.strip():
            loading.show_error("App Worker script URL is missing")
            runtime.dispose()
            raise RuntimeError("App Worker script URL is required in manifest or arguments")
        req_cfg = app_worker_config if isinstance(app_worker_config, dict) else app_spec.get("config")
        await _connect_app_worker(
            runtime,
            gate,
            doc,
            win,
            loading,
            broker,
            app_port_holder,
            app_msg_proxy,
            ready_event,
            err_holder,
            script_val.strip(),
            req_cfg,
            base_app_cfg,
        )
    else:
        runtime._app_port = app_port
        gate.safe_set(app_port, "onmessage", app_msg_proxy)
        try:
            gate.safe_call(app_port, "start", ())
        except Exception:
            err_holder[0] = None

    loading.set_stage("app_start")

    def _on_popstate(event: object) -> None:
        if runtime._disposed:
            return
        loc = _read_location_info(gate, win, js_m)
        raw_ev_state = None
        try:
            raw_ev_state = gate.safe_get(event, "state")
        except Exception:
            raw_ev_state = None
        ev_state = gate.to_py_json(raw_ev_state)
        if isinstance(ev_state, dict):
            loc["state"] = ev_state
        _send_to_app(
            {
                "type": "popstate",
                "pathname": loc["pathname"],
                "search": loc["search"],
                "hash": loc["hash"],
                "state": loc["state"],
                "scroll": _get_scroll(),
            }
        )

    pop_proxy = gate.create_proxy(_on_popstate)
    runtime._popstate_proxy = pop_proxy
    gate.safe_call(win, "addEventListener", ("popstate", pop_proxy))

    def _attach_media_listener(mql: object, field: str) -> None:
        if mql is None:
            return

        def _on_mql(_ev: object = None) -> None:
            if runtime._disposed:
                return
            try:
                matched = bool(gate.safe_get(mql, "matches"))
            except Exception:
                return
            media_state[field] = matched
            _send_to_app(
                {
                    "type": "media_ev",
                    "prefers_dark": media_state["prefers_dark"],
                    "prefers_reduced_motion": media_state["prefers_reduced_motion"],
                }
            )

        m_proxy = gate.create_proxy(_on_mql)
        try:
            gate.safe_call(mql, "addEventListener", ("change", m_proxy))
            runtime._cleanups.append(lambda: runtime._detach_target_listener(mql, "change", m_proxy))
        except Exception:
            gate.destroy_proxy(m_proxy)

    _attach_media_listener(dark_mql, "prefers_dark")
    _attach_media_listener(reduced_mql, "prefers_reduced_motion")

    def _emit_cookie_sync(_ev: object = None) -> None:
        if runtime._disposed:
            return
        _send_to_app({"type": "cookie_sync", "cookie": _safe_str_attr(gate, doc, "cookie", "")})

    def _on_visibility(_ev: object = None) -> None:
        if runtime._disposed:
            return
        try:
            vis = gate.safe_get(doc, "visibilityState")
            if not is_js_nullish(vis, js_m) and str(vis) == "hidden":
                return
        except Exception:
            vis = None
        _emit_cookie_sync()

    vis_proxy = gate.create_proxy(_on_visibility)
    try:
        gate.safe_call(doc, "addEventListener", ("visibilitychange", vis_proxy))
        runtime._cleanups.append(lambda: runtime._detach_target_listener(doc, "visibilitychange", vis_proxy))
    except Exception:
        gate.destroy_proxy(vis_proxy)

    focus_proxy = gate.create_proxy(_emit_cookie_sync)
    try:
        gate.safe_call(win, "addEventListener", ("focus", focus_proxy))
        runtime._cleanups.append(lambda: runtime._detach_target_listener(win, "focus", focus_proxy))
    except Exception:
        gate.destroy_proxy(focus_proxy)

    def _on_pagehide(ev: object = None) -> None:
        if runtime._disposed:
            return
        persisted = False
        if ev is not None:
            try:
                raw_p = gate.safe_get(ev, "persisted")
                persisted = not is_js_nullish(raw_p, js_m) and bool(raw_p)
            except Exception:
                persisted = False
        if not persisted:
            runtime.dispose()

    pagehide_proxy = gate.create_proxy(_on_pagehide)
    try:
        gate.safe_call(win, "addEventListener", ("pagehide", pagehide_proxy))
        runtime._cleanups.append(lambda: runtime._detach_target_listener(win, "pagehide", pagehide_proxy))
    except Exception:
        gate.destroy_proxy(pagehide_proxy)

    cookie_str = _safe_str_attr(gate, doc, "cookie", "")
    js_snap = snap_info.get("_js_snap")
    fast_post = None
    if js_snap is not None:
        raw_gate = getattr(win, "__wcp_js_gate", None)
        if (
            raw_gate is not None
            and not is_js_nullish(raw_gate, js_m)
            and callable(getattr(raw_gate, "postBootWithSnap", None))
        ):
            fast_post = raw_gate.postBootWithSnap
    boot_msg = {
        "type": "boot_app",
        "v": 1,
        "cookie": cookie_str,
        "cookie_header": cookie_str,
        "local_storage": local_data,
        "session_storage": session_data,
        "storage_unavailable": {"local": local_unavail, "session": session_unavail},
        "media": {
            "prefers_dark": media_state["prefers_dark"],
            "prefers_reduced_motion": media_state["prefers_reduced_motion"],
        },
        "defined_custom_elements": defined_ce,
        "scroll": _get_scroll(),
        "location": _read_location_info(gate, win, js_m),
        "local_states": manifest_rt.get_local_states(),
    }
    if fast_post is not None and js_snap is not None and app_port_holder[0] is not None:
        post_res = fast_post(app_port_holder[0], json.dumps(boot_msg), js_snap)
        if not bool(post_res[0]):
            raise JsError(str(post_res[2]), str(post_res[3]))
    else:
        boot_msg["snapshot"] = snap_info["snapshot"]
        boot_msg["body"] = snap_info["body"]
        boot_msg["head_snapshot"] = snap_info["head_snapshot"]
        boot_msg["hydration_data"] = snap_info["hydration_data"]
        _send_to_app(boot_msg)
    return runtime
