"""Pure-MicroPython wc_peer_* worker broker and 3-layer config merger."""

import asyncio
import json

from webcompy._mpy_renderer._gate import JsGate, is_js_nullish


class WorkerBrokerError(Exception):
    """Error raised during worker metadata resolution, spawning, or peer brokering."""


def _abs_url(url: str, origin: str) -> str:
    if url.startswith("/") and not url.startswith("//"):
        return f"{origin}{url}"
    return url


def _is_sequence(val: object) -> bool:
    return isinstance(val, (list, tuple))


def _dedup_ordered(items: list) -> list:
    out = []
    for item in items:
        if item not in out:
            out.append(item)
    return out


def _read_attr_str(gate: JsGate, el: object, attr_name: str) -> str:
    raw = gate.safe_call(el, "getAttribute", (attr_name,))
    if is_js_nullish(raw, gate.js_mod):
        return ""
    return str(raw)


def _normalize_config_layer(raw: object, origin: str, worker_name: str) -> dict:
    prefix = f"WebWorker {worker_name!r} " if worker_name else ""
    if not isinstance(raw, dict):
        raise WorkerBrokerError(f"{prefix}config must be a mapping.")
    normalized = {}
    for key, value in raw.items():
        if key in ("interpreter", "lockFileURL", "version"):
            if value is None:
                normalized[key] = None
            elif isinstance(value, str):
                normalized[key] = _abs_url(value, origin)
            else:
                raise WorkerBrokerError(f"{prefix}config field {key!r} must be a string or None.")
        elif key == "packages":
            if value is None:
                normalized[key] = None
            elif _is_sequence(value):
                normalized[key] = [_abs_url(str(pkg), origin) for pkg in value]  # type: ignore[attr-defined]
            else:
                raise WorkerBrokerError(f"{prefix}config field 'packages' must be a sequence.")
        elif key == "files":
            if value is None:
                normalized[key] = None
            elif isinstance(value, dict):
                norm_files = {}
                for src, dst in value.items():
                    norm_files[_abs_url(str(src), origin)] = None if dst is None else str(dst)
                normalized[key] = norm_files
            else:
                raise WorkerBrokerError(f"{prefix}config field 'files' must be a mapping.")
        elif key == "js_modules":
            if value is None:
                normalized[key] = None
            elif isinstance(value, dict):
                norm_js = {}
                for sub_key, sub_val in value.items():
                    sub_key_s = str(sub_key)
                    if sub_val is None:
                        norm_js[sub_key_s] = None
                    elif isinstance(sub_val, dict):
                        sub_norm = {}
                        for mod_src, mod_name in sub_val.items():
                            sub_norm[_abs_url(str(mod_src), origin)] = mod_name
                        norm_js[sub_key_s] = sub_norm
                    else:
                        norm_js[sub_key_s] = sub_val
                normalized[key] = norm_js
            else:
                raise WorkerBrokerError(f"{prefix}config field 'js_modules' must be a mapping.")
        else:
            normalized[key] = value
    return normalized


def _merge_js_modules(merged_js: dict, incoming: dict) -> dict:
    for sub_key, sub_val in incoming.items():
        if sub_val is None:
            merged_js.pop(sub_key, None)
        elif isinstance(sub_val, dict) and isinstance(merged_js.get(sub_key), dict):
            sub_merged = dict(merged_js[sub_key])
            for mod_src, mod_name in sub_val.items():
                if mod_name is None:
                    sub_merged.pop(mod_src, None)
                else:
                    sub_merged[mod_src] = mod_name
            if sub_merged or not sub_val:
                merged_js[sub_key] = sub_merged
            else:
                merged_js.pop(sub_key, None)
        elif isinstance(sub_val, dict):
            cleaned = {}
            for k, v in sub_val.items():
                if v is not None:
                    cleaned[k] = v
            if cleaned or not sub_val:
                merged_js[sub_key] = cleaned
        else:
            merged_js[sub_key] = sub_val
    return merged_js


def merge_config_layers(layers: list, origin: str, worker_name: str = "") -> dict:
    """Merge ordered worker config dicts and normalize relative asset URLs.

    Applies ascending precedence over base, meta, and request layers,
    prefixing root-relative non-protocol-relative URLs with ``origin``, omitting
    empty ``packages``, and enforcing ``sync_main_only=True`` and
    ``experimental_create_proxy="auto"`` defaults.

    Args:
        layers: Ordered list of configuration dictionaries.
        origin: Page URL origin without trailing slash.
        worker_name: Optional logical worker name for error diagnostics.

    Returns:
        Normalized configuration dictionary ready for ``PyWorker``.

    """
    merged = {}
    for raw_layer in layers:
        layer = _normalize_config_layer(raw_layer, origin, worker_name)
        for key, value in layer.items():
            if key == "files":
                if value is None:
                    merged.pop("files", None)
                else:
                    merged_files = dict(merged.get("files", {}))
                    for src, dst in value.items():
                        if dst is None:
                            merged_files.pop(src, None)
                        else:
                            merged_files[src] = dst
                    if merged_files or not value:
                        merged["files"] = merged_files
                    else:
                        merged.pop("files", None)
            elif key == "js_modules":
                if value is None:
                    merged.pop("js_modules", None)
                else:
                    existing_js = merged.get("js_modules")
                    base_js = dict(existing_js) if isinstance(existing_js, dict) else {}
                    merged_js = _merge_js_modules(base_js, value)
                    if merged_js or not value:
                        merged["js_modules"] = merged_js
                    else:
                        merged.pop("js_modules", None)
            elif key == "packages":
                if value is None:
                    merged.pop("packages", None)
                else:
                    existing_pkgs = merged.get("packages", [])
                    merged["packages"] = _dedup_ordered(list(existing_pkgs) + list(value))
            elif value is None:
                merged.pop(key, None)
            else:
                merged[key] = value

    if "packages" in merged and not merged["packages"]:
        del merged["packages"]
    if "sync_main_only" not in merged:
        merged["sync_main_only"] = True
    if "experimental_create_proxy" not in merged:
        merged["experimental_create_proxy"] = "auto"
    return merged


def _read_base_worker_config(doc: object, gate: JsGate) -> dict:
    py_script = gate.safe_call(doc, "querySelector", ('script[type="py"][config]',))
    if is_js_nullish(py_script, gate.js_mod):
        return {}
    attr = _read_attr_str(gate, py_script, "config").strip()
    if not attr:
        return {}
    parsed = None
    parse_err = None
    try:
        parsed = json.loads(attr)
    except (ValueError, TypeError) as exc:
        parse_err = str(exc) or type(exc).__name__
    if parse_err is not None:
        raise WorkerBrokerError(f'Invalid page <script type="py" config> JSON: {parse_err}')
    if not isinstance(parsed, dict):
        raise WorkerBrokerError('Page <script type="py" config> payload must be a JSON object.')
    return dict(parsed)


def _read_worker_config_meta(doc: object, gate: JsGate, worker_name: str) -> object:
    meta = gate.safe_call(doc, "querySelector", ('meta[name="webcompy-worker-configs"]',))
    if is_js_nullish(meta, gate.js_mod):
        return None
    raw_content = _read_attr_str(gate, meta, "content").strip()
    if not raw_content:
        return None
    mapping = None
    parse_err = None
    try:
        mapping = json.loads(raw_content)
    except (ValueError, TypeError) as exc:
        parse_err = str(exc) or type(exc).__name__
    if parse_err is not None:
        raise WorkerBrokerError(
            f"WebWorker {worker_name!r} cannot resolve config: "
            f'invalid <meta name="webcompy-worker-configs"> JSON ({parse_err}).'
        )
    if not isinstance(mapping, dict):
        raise WorkerBrokerError(
            f"WebWorker {worker_name!r} cannot resolve config: "
            '<meta name="webcompy-worker-configs"> payload must be a JSON object.'
        )
    if worker_name not in mapping:
        return None
    entry = mapping[worker_name]
    if not isinstance(entry, dict):
        raise WorkerBrokerError(
            f'WebWorker {worker_name!r} entry in <meta name="webcompy-worker-configs"> must be a JSON object.'
        )
    return entry


def resolve_worker_script_url(doc: object, gate: JsGate, worker_name: str, explicit_script: object) -> str:
    """Resolve explicit script URL or look up ``worker_name`` in document metadata.

    Args:
        doc: Browser ``document`` object.
        gate: Active :class:`JsGate` boundary instance.
        worker_name: Logical target worker name.
        explicit_script: Explicit script URL from the request, or ``None``.

    Returns:
        Resolved non-empty script URL string.

    Raises:
        WorkerBrokerError: If no explicit script was given and metadata cannot
            resolve ``worker_name``.

    """
    if isinstance(explicit_script, str) and explicit_script.strip():
        return explicit_script.strip()
    meta = gate.safe_call(doc, "querySelector", ('meta[name="webcompy-workers"]',))
    if is_js_nullish(meta, gate.js_mod):
        raise WorkerBrokerError(
            f"WebWorker {worker_name!r} requires a script URL and no <meta name='webcompy-workers'> was found."
        )
    raw_content = _read_attr_str(gate, meta, "content").strip()
    if not raw_content:
        raise WorkerBrokerError(f"WebWorker {worker_name!r} cannot resolve empty <meta name='webcompy-workers'>.")
    mapping = None
    parse_err = None
    try:
        mapping = json.loads(raw_content)
    except (ValueError, TypeError) as exc:
        parse_err = str(exc) or type(exc).__name__
    if parse_err is not None:
        raise WorkerBrokerError(
            f"WebWorker {worker_name!r} cannot resolve script URL: "
            f"invalid <meta name='webcompy-workers'> JSON ({parse_err})."
        )
    if not isinstance(mapping, dict):
        raise WorkerBrokerError(
            f"WebWorker {worker_name!r} cannot resolve script URL: "
            "<meta name='webcompy-workers'> payload must be a JSON object."
        )
    resolved = mapping.get(worker_name)
    if not isinstance(resolved, str) or not resolved.strip():
        raise WorkerBrokerError(f"WebWorker {worker_name!r} not found in <meta name='webcompy-workers'>.")
    return resolved.strip()


def resolve_worker_config(
    doc: object,
    win: object,
    gate: JsGate,
    worker_name: str,
    raw_config: object,
    inherit_config: bool = True,
    base_override: object = None,
) -> dict:
    """Resolve and merge base, meta, and request config layers for a worker spawn.

    Args:
        doc: Browser ``document`` object.
        win: Browser ``window`` object providing ``location.origin``.
        gate: Active :class:`JsGate` boundary instance.
        worker_name: Logical target worker name.
        raw_config: Optional request-level worker configuration dictionary.
        inherit_config: Whether to inherit base and ``webcompy-worker-configs`` layers.
        base_override: Optional base config dict; when provided as a ``dict``,
            replaces page ``<script type="py" config>`` discovery as the base
            layer (such as manifest-configured App Worker base config).

    Returns:
        Merged and normalized configuration dictionary.

    Raises:
        WorkerBrokerError: If any config layer is malformed.

    """
    loc = gate.safe_get(win, "location")
    origin = ""
    if not is_js_nullish(loc, gate.js_mod):
        raw_origin = gate.safe_get(loc, "origin")
        if not is_js_nullish(raw_origin, gate.js_mod):
            origin = str(raw_origin).rstrip("/")

    layers = []
    if inherit_config:
        base = dict(base_override) if isinstance(base_override, dict) else _read_base_worker_config(doc, gate)
        if base:
            layers.append(base)
        meta_cfg = _read_worker_config_meta(doc, gate, worker_name)
        if meta_cfg is not None:
            layers.append(meta_cfg)
    if raw_config is not None:
        if not isinstance(raw_config, dict):
            raise WorkerBrokerError(f"WebWorker {worker_name!r} request config must be a mapping.")
        layers.append(raw_config)
    return merge_config_layers(layers, origin, worker_name=worker_name)


def _safe_prop(gate: JsGate, obj: object, name: str) -> object:
    try:
        return gate.safe_get(obj, name)
    except Exception:
        return getattr(obj, name, None)


def _create_message_channel(gate: JsGate, js_mod: object, win: object) -> object:
    mc_ctor = _safe_prop(gate, win, "MessageChannel")
    if is_js_nullish(mc_ctor, js_mod):
        mc_ctor = _safe_prop(gate, js_mod, "MessageChannel")
    if is_js_nullish(mc_ctor, js_mod):
        raise WorkerBrokerError("MessageChannel constructor is unavailable")
    return gate.safe_new(mc_ctor, ())


def _resolve_absolute_href(gate: JsGate, js_mod: object, win: object, raw_url: str) -> str:
    loc = gate.safe_get(win, "location")
    origin = ""
    href = ""
    if not is_js_nullish(loc, js_mod):
        raw_origin = gate.safe_get(loc, "origin")
        if not is_js_nullish(raw_origin, js_mod):
            origin = str(raw_origin).rstrip("/")
        raw_href = gate.safe_get(loc, "href")
        if not is_js_nullish(raw_href, js_mod):
            href = str(raw_href)
    if raw_url.startswith("/") and not raw_url.startswith("//") and origin and origin != "null":
        return f"{origin}{raw_url}"
    url_ctor = _safe_prop(gate, win, "URL")
    if is_js_nullish(url_ctor, js_mod):
        url_ctor = _safe_prop(gate, js_mod, "URL")
    if not is_js_nullish(url_ctor, js_mod) and href:
        url_obj = gate.safe_new(url_ctor, (raw_url, href))
        resolved = gate.safe_get(url_obj, "href")
        if not is_js_nullish(resolved, js_mod):
            return str(resolved)
    return raw_url


async def await_js_promise(gate: JsGate, promise_obj: object) -> object:
    """Await a JS Promise via Approach 1A ``.then`` callbacks or a Python awaitable.

    Args:
        gate: Active :class:`JsGate` boundary instance.
        promise_obj: JS ``Promise`` or Python awaitable returned by worker boot.

    Returns:
        Resolved result value.

    Raises:
        WorkerBrokerError: If the worker ready promise rejects.

    """
    js_mod = gate.js_mod
    if is_js_nullish(promise_obj, js_mod):
        return None
    then_fn = getattr(promise_obj, "then", None)
    if callable(then_fn):
        done = asyncio.Event()
        outcome = [True, None]

        def _on_ok(val: object = None) -> None:
            outcome[0] = True
            outcome[1] = val
            done.set()

        def _on_err(err: object = None) -> None:
            outcome[0] = False
            outcome[1] = err
            done.set()

        ok_proxy = gate.create_proxy(_on_ok)
        err_proxy = gate.create_proxy(_on_err)
        try:
            gate.safe_call(promise_obj, "then", (ok_proxy, err_proxy))
            await done.wait()
        finally:
            gate.destroy_proxy(ok_proxy)
            gate.destroy_proxy(err_proxy)

        if not outcome[0]:
            raise WorkerBrokerError(str(outcome[1] or "Worker promise rejected"))
        return outcome[1]

    if hasattr(promise_obj, "__await__"):
        return await promise_obj  # type: ignore[misc]
    return promise_obj


def _safe_close_port(gate: JsGate, port: object) -> None:
    if port is None:
        return
    try:
        gate.safe_set(port, "onmessage", None)
        gate.safe_set(port, "onmessageerror", None)
        gate.safe_call(port, "close", ())
    except Exception:
        return


def _safe_post_peer_close(gate: JsGate, port: object) -> None:
    if is_js_nullish(port, gate.js_mod):
        return
    try:
        gate.post_message(port, {"type": "wc_peer_close"})
    except Exception:
        return


def _safe_terminate_worker(gate: JsGate, worker: object) -> None:
    if worker is None:
        return
    try:
        gate.safe_set(worker, "onerror", None)
        gate.safe_call(worker, "terminate", ())
    except Exception:
        return


class MainThreadWorkerBroker:
    """Main-thread ``wc_peer_*`` broker managing shared and dedicated ``PyWorker``s.

    Resolves worker metadata and 3-layer configs, pools shared Single-Writer
    ``PyWorker`` instances by reference count, tracks and reclaims dedicated
    ``lease_id`` instances on release or caller teardown, and bridges direct
    ``MessageChannel`` endpoints across App and Compute workers.

    Args:
        doc: Browser ``document`` object.
        win: Browser ``window`` object.
        gate: Active :class:`JsGate` boundary instance.
        worker_factory: Optional callable ``(script_url, cfg) -> worker_handle``
            used in tests; defaults to PyScript ``PyWorker``.
        base_config: Optional fallback base worker configuration dictionary.

    """

    def __init__(
        self,
        doc: object,
        win: object,
        gate: JsGate,
        worker_factory: object = None,
        base_config: object = None,
    ) -> None:
        self._doc = doc
        self._win = win
        self._gate = gate
        self._js = gate.js_mod
        self._worker_factory = worker_factory
        self._base_config = dict(base_config) if isinstance(base_config, dict) else None
        self._shared_workers = {}
        self._shared_spawning = {}
        self._dedicated_leases = {}
        self._lease_counter = 0
        self._rpc_relay_count = 0
        self._bg_tasks = []
        self._disposed = False

    @property
    def rpc_relay_count(self) -> int:
        """Number of ``wc_rpc`` payload frames relayed through this broker (always ``0``)."""
        return self._rpc_relay_count

    @property
    def shared_workers(self) -> dict:
        """Read-only view dictionary of active shared worker entries."""
        return self._shared_workers

    @property
    def dedicated_leases(self) -> dict:
        """Read-only view dictionary of active dedicated lease entries."""
        return self._dedicated_leases

    def spawn_raw_worker(self, script_url: str, cfg: dict) -> object:
        """Instantiate a Pyodide ``PyWorker`` through Approach 1A or mock factory.

        Args:
            script_url: Absolute worker script URL.
            cfg: Normalized worker config dictionary.

        Returns:
            Newly instantiated ``PyWorker`` proxy or mock worker handle.

        Raises:
            WorkerBrokerError: If no ``PyWorker`` constructor is available.

        """
        if callable(self._worker_factory):
            return self._worker_factory(script_url, cfg)  # type: ignore[call-overload]

        try:
            import _pyscript  # type: ignore[import-not-found]
        except ImportError:
            _pyscript = None

        js_cfg = self._gate.to_js_json(cfg)
        worker_opts: dict = {"type": "pyodide"}
        raw_ver = cfg.get("version") or cfg.get("interpreter")
        if isinstance(raw_ver, str) and raw_ver.strip():
            worker_opts["version"] = raw_ver.strip()

        if _pyscript is not None and hasattr(_pyscript, "PyWorker"):
            js_opts = self._gate.to_js_json(worker_opts)
            self._gate.safe_set(js_opts, "config", js_cfg)
            return self._gate.safe_call(_pyscript, "PyWorker", (script_url, js_opts))

        ps_mod = self._gate.pyscript_mod
        py_worker_fn = getattr(ps_mod, "PyWorker", None) if ps_mod is not None else None
        if callable(py_worker_fn):
            worker_opts["config"] = js_cfg
            return py_worker_fn(script_url, **worker_opts)

        raise WorkerBrokerError("pyscript.PyWorker is not available to spawn worker")

    async def _boot_pyworker(self, worker_name: str, worker_id: str, req: dict) -> dict:
        raw_script = resolve_worker_script_url(self._doc, self._gate, worker_name, req.get("script"))
        script_url = _resolve_absolute_href(self._gate, self._js, self._win, raw_script)
        inherit_config = req.get("inherit_config", True)
        if not isinstance(inherit_config, bool):
            raise WorkerBrokerError(f"WebWorker {worker_name!r} inherit_config must be a bool")
        cfg = resolve_worker_config(
            self._doc,
            self._win,
            self._gate,
            worker_name,
            req.get("config"),
            inherit_config=inherit_config,
            base_override=self._base_config,
        )

        ch = _create_message_channel(self._gate, self._js, self._win)
        port1 = self._gate.safe_get(ch, "port1")
        port2 = self._gate.safe_get(ch, "port2")
        proxies = []
        ready_event = asyncio.Event()
        err_holder: list = [None]
        port2_transferred = [False]
        py_worker = None

        def _send_reply_on_port(payload: dict, transfer: object = None) -> None:
            self._gate.post_message(port1, payload, transfer)

        def _on_ctrl_msg(event: object) -> None:
            raw_data = self._gate.safe_get(event, "data")
            data = self._gate.to_py_json(raw_data)
            if not isinstance(data, dict):
                return
            msg_type = data.get("type")
            if msg_type == "__webcompy_ready__":
                ready_event.set()
                return
            if msg_type == "wc_error":
                err_holder[0] = str(data.get("error", "Worker initialization failed"))
                ready_event.set()
                return
            if msg_type == "wc_rpc":
                self._rpc_relay_count += 1
                return
            if msg_type == "wc_peer_request":
                self._bg_tasks = [t for t in self._bg_tasks if not t.done()]
                task = asyncio.create_task(self.handle_peer_request(worker_id, worker_name, _send_reply_on_port, data))
                self._bg_tasks.append(task)
                return
            if msg_type == "wc_peer_release":
                raw_lease = data.get("lease_id")
                if isinstance(raw_lease, str) and raw_lease:
                    self.handle_peer_release(raw_lease)

        def _on_worker_err(event: object) -> None:
            msg = None
            for field in ("message", "error"):
                try:
                    cand = self._gate.safe_get(event, field)
                    if not is_js_nullish(cand, self._js):
                        msg = str(cand)
                        break
                except Exception:
                    continue
            err_holder[0] = msg or str(event)
            ready_event.set()

        try:
            py_worker = self.spawn_raw_worker(script_url, cfg)
            msg_proxy = self._gate.create_proxy(_on_ctrl_msg)
            err_proxy = self._gate.create_proxy(_on_worker_err)
            proxies.append(msg_proxy)
            proxies.append(err_proxy)

            self._gate.safe_set(py_worker, "onerror", err_proxy)
            self._gate.safe_set(port1, "onmessage", msg_proxy)
            self._gate.safe_call(port1, "start", ())

            ready_prop = self._gate.safe_get(py_worker, "ready")
            await await_js_promise(self._gate, ready_prop)
            if err_holder[0] is not None:
                raise WorkerBrokerError(str(err_holder[0]))

            self._gate.post_message(py_worker, {"type": "wc_init", "name": worker_name}, (port2,))
            port2_transferred[0] = True
            await ready_event.wait()
            if err_holder[0] is not None:
                raise WorkerBrokerError(str(err_holder[0]))
        except Exception:
            if not port2_transferred[0]:
                _safe_close_port(self._gate, port2)
            _safe_close_port(self._gate, port1)
            _safe_terminate_worker(self._gate, py_worker)
            for proxy in proxies:
                self._gate.destroy_proxy(proxy)
            proxies.clear()
            raise

        return {
            "worker_id": worker_id,
            "worker_name": worker_name,
            "worker": py_worker,
            "ctrl_port": port1,
            "proxies": proxies,
            "refs": [],
        }

    def _teardown_entry(self, entry: dict) -> None:
        _safe_close_port(self._gate, entry.get("ctrl_port"))
        _safe_terminate_worker(self._gate, entry.get("worker"))
        for proxy in entry.get("proxies", []):
            self._gate.destroy_proxy(proxy)
        entry["proxies"] = []

    async def _acquire_shared(self, worker_name: str, caller_id: str, req: dict) -> tuple:
        existing = self._shared_workers.get(worker_name)
        if existing is not None:
            added_ref = caller_id not in existing["refs"]
            if added_ref:
                existing["refs"].append(caller_id)
            return existing, added_ref

        inflight = self._shared_spawning.get(worker_name)
        if inflight is not None:
            done_ev = asyncio.Event()
            inflight["waiters"].append(done_ev)
            await done_ev.wait()
            if inflight["error"] is not None:
                raise WorkerBrokerError(str(inflight["error"]))
            if self._disposed:
                raise WorkerBrokerError("Worker broker disposed")
            entry = self._shared_workers.get(worker_name)
            if entry is None:
                raise WorkerBrokerError(f"Shared worker {worker_name!r} is no longer available")
            added_ref = caller_id not in entry["refs"]
            if added_ref:
                entry["refs"].append(caller_id)
            return entry, added_ref

        holder = {"waiters": [], "error": None}
        self._shared_spawning[worker_name] = holder
        try:
            entry = await self._boot_pyworker(worker_name, f"shared:{worker_name}", req)
            if self._disposed:
                self._teardown_entry(entry)
                raise WorkerBrokerError("Worker broker disposed")
            entry["refs"].append(caller_id)
            self._shared_workers[worker_name] = entry
            return entry, True
        except BaseException as exc:
            holder["error"] = str(exc) or type(exc).__name__
            raise
        finally:
            self._shared_spawning.pop(worker_name, None)
            for waiter in holder["waiters"]:
                waiter.set()

    def _bridge_channel(
        self,
        entry: dict,
        reply_post_fn: object,
        req_id: int,
        lease_id: object,
    ) -> None:
        ch = _create_message_channel(self._gate, self._js, self._win)
        p_caller = self._gate.safe_get(ch, "port1")
        p_target = self._gate.safe_get(ch, "port2")
        try:
            self._gate.post_message(entry["ctrl_port"], {"type": "wc_peer_attach"}, (p_target,))
        except Exception:
            _safe_close_port(self._gate, p_target)
            _safe_close_port(self._gate, p_caller)
            raise

        try:
            if callable(reply_post_fn):
                reply_post_fn(
                    {"type": "wc_peer_ready", "req_id": req_id, "lease_id": lease_id},
                    (p_caller,),
                )
        except Exception:
            _safe_post_peer_close(self._gate, p_caller)
            _safe_close_port(self._gate, p_caller)
            raise

    async def handle_peer_request(
        self,
        sender_id: str,
        sender_name: str,
        reply_post_fn: object,
        req: dict,
    ) -> None:
        """Process one inbound ``wc_peer_request`` and bridge a ``MessageChannel``.

        Args:
            sender_id: Unique caller identifier used for ref-counting and lease tracking.
            sender_name: Logical caller worker name (or ``"__app__"``).
            reply_post_fn: Callable posting ``(msg_dict, transfer_list)`` back to caller.
            req: Parsed ``wc_peer_request`` dictionary.

        """
        raw_req_id = req.get("req_id")
        if isinstance(raw_req_id, bool) or not isinstance(raw_req_id, int):
            return
        req_id = raw_req_id
        target_name = str(req.get("target", "") or "")
        shared = bool(req.get("shared", True))

        def _post_err(err_text: str) -> None:
            if callable(reply_post_fn):
                try:
                    reply_post_fn({"type": "wc_peer_error", "req_id": req_id, "error": err_text}, None)
                except Exception:
                    return

        if not target_name:
            _post_err("Missing target worker name in wc_peer_request")
            return
        if target_name == sender_name:
            _post_err(f"Worker {sender_name!r} cannot connect to itself")
            return

        entry = None
        lease_id = None
        added_shared_ref = False
        try:
            if shared:
                entry, added_shared_ref = await self._acquire_shared(target_name, sender_id, req)
            else:
                self._lease_counter += 1
                lease_id = f"lease-{self._lease_counter}"
                entry = await self._boot_pyworker(target_name, lease_id, req)
                if self._disposed:
                    self._teardown_entry(entry)
                    _post_err("Worker broker disposed")
                    return
                entry["lease_id"] = lease_id
                entry["owner_id"] = sender_id
                self._dedicated_leases[lease_id] = entry

            self._bridge_channel(entry, reply_post_fn, req_id, lease_id)
        except Exception as exc:
            if lease_id is not None and lease_id in self._dedicated_leases:
                self.handle_peer_release(lease_id)
            elif shared and added_shared_ref and entry is not None:
                refs = entry.get("refs", [])
                if sender_id in refs:
                    refs.remove(sender_id)
                if not refs and self._shared_workers.get(target_name) is entry:
                    self._shared_workers.pop(target_name, None)
                    worker_id = entry.get("worker_id")
                    self._teardown_entry(entry)
                    if isinstance(worker_id, str):
                        self.release_owner(worker_id)
            _post_err(str(exc))

    def handle_peer_release(self, lease_id: str) -> None:
        """Terminate the dedicated ``PyWorker`` bound to ``lease_id``.

        Args:
            lease_id: Dedicated peer lease identifier previously returned in
                ``wc_peer_ready``.

        """
        entry = self._dedicated_leases.pop(lease_id, None)
        if entry is None:
            return
        worker_id = entry.get("worker_id")
        self._teardown_entry(entry)
        if isinstance(worker_id, str):
            self.release_owner(worker_id)

    def release_owner(self, owner_id: str) -> None:
        """Reclaim dedicated leases and decrement shared worker refs for ``owner_id``.

        Args:
            owner_id: Caller identity (e.g. ``"__app__"`` or another lease ID).

        """
        owned_leases = [lid for lid, item in self._dedicated_leases.items() if item.get("owner_id") == owner_id]
        for lid in owned_leases:
            self.handle_peer_release(lid)

        to_terminate = []
        for wname, item in self._shared_workers.items():
            refs = item.get("refs", [])
            if owner_id in refs:
                refs.remove(owner_id)
                if not refs:
                    to_terminate.append(wname)
        for wname in to_terminate:
            dead = self._shared_workers.pop(wname, None)
            if dead is not None:
                dead_id = dead.get("worker_id")
                self._teardown_entry(dead)
                if isinstance(dead_id, str):
                    self.release_owner(dead_id)

    def dispose(self) -> None:
        """Terminate all managed shared and dedicated workers and close control ports."""
        if self._disposed:
            return
        self._disposed = True
        for task in self._bg_tasks:
            if not task.done():
                task.cancel()
        self._bg_tasks.clear()
        for lid in list(self._dedicated_leases):
            entry = self._dedicated_leases.pop(lid, None)
            if entry is not None:
                self._teardown_entry(entry)
        for wname in list(self._shared_workers):
            entry = self._shared_workers.pop(wname, None)
            if entry is not None:
                self._teardown_entry(entry)
