"""MicroPython hybrid main-thread bootstrap orchestrating Phase 1, App Worker, and Phase 2."""

import asyncio

from webcompy._mpy_renderer._broker import (
    MainThreadWorkerBroker,
    _create_message_channel,
    _resolve_absolute_href,
    _safe_close_port,
    await_js_promise,
    resolve_worker_config,
)
from webcompy._mpy_renderer._gate import JsGate, is_js_nullish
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
    if not is_js_nullish(loc, js_mod):
        raw_path = gate.safe_get(loc, "pathname")
        raw_search = gate.safe_get(loc, "search")
        raw_hash = gate.safe_get(loc, "hash")
        if not is_js_nullish(raw_path, js_mod) and str(raw_path):
            pathname = str(raw_path)
        if not is_js_nullish(raw_search, js_mod):
            search = str(raw_search)
        if not is_js_nullish(raw_hash, js_mod):
            hash_str = str(raw_hash)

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

    def _detach_popstate(self, proxy: object) -> None:
        try:
            self.gate.safe_call(self.gate.window, "removeEventListener", ("popstate", proxy))
        except Exception:
            self.gate.destroy_proxy(proxy)
            return
        self.gate.destroy_proxy(proxy)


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
    except Exception:
        if not port2_transferred[0]:
            _safe_close_port(gate, port2)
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

    applier = PatchApplier(
        snap_info["nodes"],
        doc,
        win,
        gate,
        _send_to_app,
        children_ids=snap_info["children_ids"],
        parent_of=snap_info["parent_of"],
    )
    runtime = HybridMainRuntime(gate, loading, manifest_rt, applier, broker)
    runtime._err_cleanup = gate.install_global_error_hooks(
        lambda kind, msg: runtime.global_errors.append((kind, msg)),
    )

    ready_event = asyncio.Event()
    err_holder: list = [None]

    def _on_app_msg(event: object) -> None:
        if runtime._disposed:
            return
        raw_data = gate.safe_get(event, "data")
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
        if msg_type == "worker_error":
            err_text = str(data.get("error", "App worker error"))
            runtime.worker_errors.append(err_text)
            err_holder[0] = err_text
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
            }
        )

    pop_proxy = gate.create_proxy(_on_popstate)
    runtime._popstate_proxy = pop_proxy
    gate.safe_call(win, "addEventListener", ("popstate", pop_proxy))

    boot_msg = {
        "type": "boot_app",
        "v": 1,
        "snapshot": snap_info["snapshot"],
        "head_snapshot": snap_info["head_snapshot"],
        "hydration_data": snap_info["hydration_data"],
        "cookie_header": _safe_str_attr(gate, doc, "cookie", ""),
        "location": _read_location_info(gate, win, js_m),
        "local_states": manifest_rt.get_local_states(),
    }
    _send_to_app(boot_msg)
    return runtime
