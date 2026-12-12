"""Browser Web Worker port implemented on PyScript ``PyWorker`` and ``MessageChannel``."""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._worker import PeerChannelRequest, WorkerConnection, WorkerDescriptor, WorkerPort
from webcompy.utils._environment import ENVIRONMENT


def _bytes_to_arraybuffer(js_browser: Any, to_js: Any, buf: bytes) -> Any:
    u8 = js_browser.Uint8Array.new(to_js(buf))
    ab = u8.buffer
    byte_offset = int(getattr(u8, "byteOffset", 0))
    byte_length = int(getattr(u8, "byteLength", len(buf)))
    total_length = int(getattr(ab, "byteLength", byte_length))
    if byte_offset != 0 or total_length != byte_length:
        return ab.slice(byte_offset, byte_offset + byte_length)
    return ab


def _is_js_none(js_browser: Any, value: Any) -> bool:
    if value is None:
        return True
    pyscript = getattr(js_browser, "pyscript", None)
    ffi = getattr(pyscript, "ffi", None) if pyscript is not None else None
    is_none_fn = getattr(ffi, "is_none", None)
    if callable(is_none_fn):
        return bool(is_none_fn(value))
    return False


def _query_selector(js_browser: Any, selector: str) -> Any:
    el = js_browser.document.querySelector(selector)
    if el is None or not el or _is_js_none(js_browser, el):
        return None
    return el


def _arraybuffers_to_bytes(js_browser: Any, raw_buffers: Any) -> tuple[bytes, ...]:
    if raw_buffers is None or not raw_buffers or _is_js_none(js_browser, raw_buffers):
        return ()
    result: list[bytes] = []
    for item in raw_buffers:
        view = js_browser.Uint8Array.new(item)
        if hasattr(view, "to_bytes"):
            result.append(view.to_bytes())
        else:
            result.append(bytes(int(view[i]) for i in range(int(view.length))))
    return tuple(result)


def _abs_url(url: str, origin: str) -> str:
    return f"{origin}{url}" if url.startswith("/") and not url.startswith("//") else url


def _read_base_worker_config(js_browser: Any) -> dict[str, Any]:
    py_script = _query_selector(js_browser, 'script[type="py"][config]')
    if py_script is None:
        return {}
    attr = py_script.getAttribute("config")
    if not isinstance(attr, str) or not attr.strip():
        return {}
    try:
        parsed = json.loads(attr)
    except (ValueError, TypeError) as exc:
        raise WebComPyException(f'Invalid page <script type="py" config> JSON: {exc}') from exc
    if not isinstance(parsed, Mapping):
        raise WebComPyException('Page <script type="py" config> payload must be a JSON object.')
    return dict(parsed)


def _read_worker_config_meta(js_browser: Any, worker_name: str) -> Mapping[str, Any] | None:
    meta = _query_selector(js_browser, 'meta[name="webcompy-worker-configs"]')
    if meta is None:
        return None
    raw_content = meta.getAttribute("content")
    if not isinstance(raw_content, str) or not raw_content.strip():
        return None
    try:
        mapping = json.loads(raw_content)
    except (ValueError, TypeError) as exc:
        raise WebComPyException(
            f'WebWorker {worker_name!r} cannot resolve config: invalid <meta name="webcompy-worker-configs"> JSON ({exc}).'
        ) from exc
    if not isinstance(mapping, Mapping):
        raise WebComPyException(
            f"WebWorker {worker_name!r} cannot resolve config: "
            '<meta name="webcompy-worker-configs"> payload must be a JSON object.'
        )
    if worker_name not in mapping:
        return None
    entry = mapping[worker_name]
    if not isinstance(entry, Mapping):
        raise WebComPyException(
            f"WebWorker {worker_name!r} cannot resolve config: "
            'entry in <meta name="webcompy-worker-configs"> must be a JSON object.'
        )
    return entry


def _normalize_config_layer(
    raw: Mapping[str, Any],
    origin: str,
    *,
    worker_name: str = "",
) -> dict[str, Any]:
    prefix = f"WebWorker {worker_name!r} " if worker_name else ""
    if not isinstance(raw, Mapping):
        raise WebComPyException(f"{prefix}config must be a mapping.")
    normalized: dict[str, Any] = {}
    for key, value in raw.items():
        if key in ("interpreter", "lockFileURL", "version"):
            if value is None:
                normalized[key] = None
            elif isinstance(value, str):
                normalized[key] = _abs_url(value, origin)
            else:
                raise WebComPyException(f"{prefix}config field {key!r} must be a string or None.")
        elif key == "packages":
            if value is None:
                normalized[key] = None
            elif isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
                normalized[key] = [_abs_url(str(pkg), origin) for pkg in value]
            else:
                raise WebComPyException(f"{prefix}config field 'packages' must be a sequence.")
        elif key == "files":
            if value is None:
                normalized[key] = None
            elif isinstance(value, Mapping):
                normalized[key] = {
                    _abs_url(str(src), origin): (None if dst is None else str(dst)) for src, dst in value.items()
                }
            else:
                raise WebComPyException(f"{prefix}config field 'files' must be a mapping.")
        elif key == "js_modules":
            if value is None:
                normalized[key] = None
            elif isinstance(value, Mapping):
                norm_js: dict[str, Any] = {}
                for sub_key, sub_val in value.items():
                    if sub_val is None:
                        norm_js[str(sub_key)] = None
                    elif isinstance(sub_val, Mapping):
                        norm_js[str(sub_key)] = {_abs_url(str(src), origin): mod for src, mod in sub_val.items()}
                    else:
                        norm_js[str(sub_key)] = sub_val
                normalized[key] = norm_js
            else:
                raise WebComPyException(f"{prefix}config field 'js_modules' must be a mapping.")
        else:
            normalized[key] = value
    return normalized


def _merge_config_layers(
    layers: Sequence[Mapping[str, Any]],
    origin: str,
    *,
    worker_name: str = "",
) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for raw_layer in layers:
        layer = _normalize_config_layer(raw_layer, origin, worker_name=worker_name)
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
                    merged_js = dict(existing_js) if isinstance(existing_js, Mapping) else {}
                    for sub_key, sub_val in value.items():
                        if sub_val is None:
                            merged_js.pop(sub_key, None)
                        elif isinstance(sub_val, Mapping) and isinstance(merged_js.get(sub_key), Mapping):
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
                        elif isinstance(sub_val, Mapping):
                            sub_cleaned = {k: v for k, v in sub_val.items() if v is not None}
                            if sub_cleaned or not sub_val:
                                merged_js[sub_key] = sub_cleaned
                        else:
                            merged_js[sub_key] = sub_val
                    if merged_js or not value:
                        merged["js_modules"] = merged_js
                    else:
                        merged.pop("js_modules", None)
            elif key == "packages":
                if value is None:
                    merged.pop("packages", None)
                else:
                    existing_pkgs = merged.get("packages", [])
                    merged["packages"] = list(dict.fromkeys([*existing_pkgs, *value]))
            elif value is None:
                merged.pop(key, None)
            else:
                merged[key] = value

    if "packages" in merged and not merged["packages"]:
        del merged["packages"]
    merged.setdefault("sync_main_only", True)
    merged.setdefault("experimental_create_proxy", "auto")
    return merged


def _normalize_worker_config(
    js_browser: Any,
    raw_config: Mapping[str, Any] | None,
    *,
    meta_config: Mapping[str, Any] | None = None,
    inherit_config: bool = True,
    worker_name: str = "",
) -> dict[str, Any]:
    origin = str(js_browser.window.location.origin).rstrip("/")
    layers: list[Mapping[str, Any]] = []
    if inherit_config:
        base = _read_base_worker_config(js_browser)
        if base:
            layers.append(base)
        if meta_config is not None:
            layers.append(meta_config)
    if raw_config is not None:
        layers.append(raw_config)
    return _merge_config_layers(layers, origin, worker_name=worker_name)


def _teardown_worker_resources(py_worker: Any, port1: Any, proxies: list[Any]) -> None:
    with contextlib.suppress(Exception):
        port1.onmessage = None
        port1.onmessageerror = None
    with contextlib.suppress(Exception):
        py_worker.onerror = None
    with contextlib.suppress(Exception):
        port1.close()
    with contextlib.suppress(Exception):
        py_worker.terminate()
    for proxy in proxies:
        if hasattr(proxy, "destroy"):
            with contextlib.suppress(Exception):
                proxy.destroy()
    proxies.clear()


class BrowserWorkerConnection(WorkerConnection):
    """Live worker connection communicating over a dedicated ``MessagePort``."""

    def __init__(
        self,
        js_browser: Any,
        worker: Any,
        port: Any,
        proxies: list[Any],
    ) -> None:
        self._browser = js_browser
        self._worker = worker
        self._port = port
        self._proxies = proxies
        self._ready = True
        self._closed = False
        self._on_message_cb: Callable[[str, tuple[bytes, ...]], None] | None = None
        self._on_error_cb: Callable[[Exception], None] | None = None
        self._on_peer_request_cb: Callable[[PeerChannelRequest], None] | None = None
        self._on_peer_release_cb: Callable[[str], None] | None = None
        self._pending_messages: list[tuple[str, tuple[bytes, ...]]] = []
        self._pending_errors: list[Exception] = []
        self._pending_peer_requests: list[PeerChannelRequest] = []
        self._pending_peer_releases: list[str] = []

    @property
    def ready(self) -> bool:
        """Whether the channel is connected and accepting messages."""
        return self._ready and not self._closed

    def _post_control(self, msg: Mapping[str, Any], transfer: Sequence[Any] = ()) -> None:
        if not self.ready:
            raise WebComPyException("Worker connection is closed")
        ffi = self._browser.pyscript.ffi
        js_msg = ffi.to_js(dict(msg), dict_converter=self._browser.Object.fromEntries)
        if transfer:
            self._port.postMessage(js_msg, ffi.to_js(list(transfer)))
        else:
            self._port.postMessage(js_msg)

    def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
        """Send an RPC frame and detached ``ArrayBuffer`` list to the worker.

        Args:
            payload: Encoded JSON frame payload.
            buffers: Binary byte segments transferred zero-copy.

        Raises:
            WebComPyException: If the connection has already closed.

        """
        if not self.ready:
            raise WebComPyException("Worker connection is closed")
        ffi = self._browser.pyscript.ffi
        js_buffers = [_bytes_to_arraybuffer(self._browser, ffi.to_js, b) for b in buffers]
        msg_dict: dict[str, Any] = {"type": "wc_rpc", "payload": payload}
        if js_buffers:
            msg_dict["buffers"] = js_buffers
        js_msg = ffi.to_js(msg_dict, dict_converter=self._browser.Object.fromEntries)
        if js_buffers:
            self._port.postMessage(js_msg, ffi.to_js(js_buffers))
        else:
            self._port.postMessage(js_msg)

    def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None:
        """Register the inbound message handler and flush buffered messages.

        Args:
            callback: Callable invoked with ``(payload, buffers)``.

        """
        self._on_message_cb = callback
        if self._pending_messages:
            pending = self._pending_messages[:]
            self._pending_messages.clear()
            for payload, buffers in pending:
                callback(payload, buffers)

    def on_error(self, callback: Callable[[Exception], None]) -> None:
        """Register the error callback and flush buffered errors.

        Args:
            callback: Callable invoked with fatal worker errors.

        """
        self._on_error_cb = callback
        if self._pending_errors:
            pending = self._pending_errors[:]
            self._pending_errors.clear()
            for error in pending:
                callback(error)

    def on_peer_request(self, handler: Callable[[PeerChannelRequest], None]) -> None:
        """Register the peer channel request handler and flush buffered requests.

        Args:
            handler: Callable invoked with each :class:`PeerChannelRequest`.

        """
        self._on_peer_request_cb = handler
        if self._pending_peer_requests:
            pending = self._pending_peer_requests[:]
            self._pending_peer_requests.clear()
            for request in pending:
                handler(request)

    def on_peer_release(self, handler: Callable[[str], None]) -> None:
        """Register the peer lease release handler and flush buffered releases.

        Args:
            handler: Callable invoked with each released ``lease_id``.

        """
        self._on_peer_release_cb = handler
        if self._pending_peer_releases:
            pending = self._pending_peer_releases[:]
            self._pending_peer_releases.clear()
            for lease_id in pending:
                handler(lease_id)

    def reject_peer_request(self, req_id: int, error: str) -> None:
        """Send a peer channel error response to the requesting worker.

        Args:
            req_id: Request correlation identifier from the worker request.
            error: Failure message surfaced to the caller.

        """
        if not self.ready:
            return
        with contextlib.suppress(Exception):
            self._post_control({"type": "wc_peer_error", "req_id": req_id, "error": error})

    def _deliver_message(self, payload: str, buffers: tuple[bytes, ...]) -> None:
        if self._closed:
            return
        if self._on_message_cb is not None:
            self._on_message_cb(payload, buffers)
        else:
            self._pending_messages.append((payload, buffers))

    def _deliver_error(self, error: Exception) -> None:
        self._ready = False
        if self._closed:
            return
        if self._on_error_cb is not None:
            self._on_error_cb(error)
        else:
            self._pending_errors.append(error)

    def _deliver_peer_request(self, request: PeerChannelRequest) -> None:
        if self._closed:
            return
        if self._on_peer_request_cb is not None:
            self._on_peer_request_cb(request)
        else:
            self._pending_peer_requests.append(request)

    def _deliver_peer_release(self, lease_id: str) -> None:
        if self._closed:
            return
        if self._on_peer_release_cb is not None:
            self._on_peer_release_cb(lease_id)
        else:
            self._pending_peer_releases.append(lease_id)

    def _close_sync(self) -> None:
        """Synchronously detach JS handlers, destroy proxies, and terminate the worker."""
        if self._closed:
            return
        self._closed = True
        self._ready = False
        self._on_message_cb = None
        self._on_error_cb = None
        self._on_peer_request_cb = None
        self._on_peer_release_cb = None
        self._pending_messages.clear()
        self._pending_errors.clear()
        self._pending_peer_requests.clear()
        self._pending_peer_releases.clear()
        _teardown_worker_resources(self._worker, self._port, self._proxies)

    async def close(self) -> None:
        """Close the ``MessagePort`` channel and terminate the ``PyWorker``."""
        self._close_sync()


class BrowserWorkerPort(WorkerPort):
    """Browser ``WorkerPort`` spawning non-COI PyScript ``PyWorker`` instances."""

    def __init__(self) -> None:
        if ENVIRONMENT != "pyscript":
            raise WebComPyException("BrowserWorkerPort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser

    def _resolve_worker_script_url(self, worker: WorkerDescriptor) -> str:
        explicit = worker.script.strip() if isinstance(worker.script, str) else ""
        if explicit:
            return explicit
        meta = _query_selector(self._browser, 'meta[name="webcompy-workers"]')
        if meta is None:
            raise WebComPyException(
                f"WebWorker {worker.name!r} requires a script URL: no explicit script "
                'and no <meta name="webcompy-workers"> element found in document.'
            )
        raw_content = meta.getAttribute("content")
        if not isinstance(raw_content, str) or not raw_content.strip():
            raise WebComPyException(
                f'WebWorker {worker.name!r} cannot resolve script URL: <meta name="webcompy-workers"> content is empty.'
            )
        try:
            mapping = json.loads(raw_content)
        except (ValueError, TypeError) as exc:
            raise WebComPyException(
                f"WebWorker {worker.name!r} cannot resolve script URL: "
                f'invalid <meta name="webcompy-workers"> JSON ({exc}).'
            ) from exc
        if not isinstance(mapping, Mapping):
            raise WebComPyException(
                f"WebWorker {worker.name!r} cannot resolve script URL: "
                '<meta name="webcompy-workers"> payload must be a JSON object.'
            )
        resolved = mapping.get(worker.name)
        if not isinstance(resolved, str) or not resolved.strip():
            raise WebComPyException(
                f"WebWorker {worker.name!r} cannot resolve script URL: "
                'worker entry was not found in <meta name="webcompy-workers">.'
            )
        return resolved.strip()

    async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection:
        """Spawn a PyScript ``PyWorker`` and complete the ``MessageChannel`` handshake.

        Uses ``worker.script`` directly when non-empty, or falls back to resolving
        ``worker.name`` from ``<meta name="webcompy-workers">`` in the document.
        When ``inherit_config`` is ``True`` (the default), merges base page
        configuration, any per-worker entry in
        ``<meta name="webcompy-worker-configs">``, and ``worker.config`` in
        ascending precedence; when ``inherit_config`` is ``False``, only
        ``worker.config`` is normalized. Forwards any resolved ``version`` or
        ``interpreter`` URL to ``pyscript.PyWorker`` so local runtimes apply
        inside the worker.

        Args:
            worker: Worker descriptor providing ``name``, optional ``script``,
                ``config``, and optional ``inherit_config``.

        Returns:
            Connected :class:`BrowserWorkerConnection`.

        Raises:
            WebComPyException: If the worker script URL or configuration cannot
                be resolved or worker initialization fails.

        """
        raw_script = self._resolve_worker_script_url(worker)
        if not raw_script:
            raise WebComPyException(f"WebWorker {worker.name!r} requires a script URL in the browser")
        inherit_config = getattr(worker, "inherit_config", True)
        if not isinstance(inherit_config, bool):
            raise WebComPyException(f"WebWorker {worker.name!r} inherit_config must be a bool")
        script_url = str(self._browser.window.URL.new(raw_script, str(self._browser.window.location.href)).href)
        meta_config = _read_worker_config_meta(self._browser, worker.name) if inherit_config else None
        cfg = _normalize_worker_config(
            self._browser,
            worker.config,
            meta_config=meta_config,
            inherit_config=inherit_config,
            worker_name=worker.name,
        )
        ffi = self._browser.pyscript.ffi
        worker_kwargs: dict[str, Any] = {
            "type": "pyodide",
            "config": ffi.to_js(cfg, dict_converter=self._browser.Object.fromEntries),
        }
        worker_version = cfg.get("version") or cfg.get("interpreter")
        if isinstance(worker_version, str) and worker_version.strip():
            worker_kwargs["version"] = worker_version.strip()
        py_worker = self._browser.pyscript.PyWorker(  # type: ignore[attr-defined]
            script_url,
            **worker_kwargs,
        )

        channel = self._browser.MessageChannel.new()
        port1 = channel.port1
        port2 = channel.port2
        loop = asyncio.get_running_loop()
        worker_ready_future: asyncio.Future[None] = loop.create_future()
        ready_future: asyncio.Future[None] = loop.create_future()
        worker_ready_task: asyncio.Task[None] | None = None
        proxies: list[Any] = []
        conn: BrowserWorkerConnection | None = None
        port2_transferred = False
        connected = False

        def _cleanup_on_failure() -> None:
            if worker_ready_task is not None and not worker_ready_task.done():
                worker_ready_task.cancel()
            for fut in (worker_ready_future, ready_future):
                if fut.done() and not fut.cancelled():
                    with contextlib.suppress(BaseException):
                        fut.exception()
            if not port2_transferred:
                with contextlib.suppress(Exception):
                    port2.close()
            if conn is not None:
                conn._close_sync()
                return
            _teardown_worker_resources(py_worker, port1, proxies)

        def _fail(exc: Exception) -> None:
            if not worker_ready_future.done():
                worker_ready_future.set_exception(exc)
            elif not ready_future.done():
                ready_future.set_exception(exc)
            elif conn is not None:
                conn._deliver_error(exc)

        def _on_worker_error(event: Any) -> None:
            msg = getattr(event, "message", None) or getattr(event, "error", None) or str(event)
            _fail(WebComPyException(f"WebWorker {worker.name!r} error: {msg}"))

        def _on_message_error(_event: Any) -> None:
            _fail(WebComPyException(f"WebWorker {worker.name!r} message serialization error"))

        def _on_port_message(event: Any) -> None:
            data = event.data
            msg_type = getattr(data, "type", None)
            if msg_type == "__webcompy_ready__":
                if not ready_future.done():
                    ready_future.set_result(None)
                return
            if msg_type == "wc_error":
                err_msg = str(getattr(data, "error", "Worker runtime error"))
                _fail(WebComPyException(err_msg))
                return
            if msg_type == "wc_rpc":
                payload = str(getattr(data, "payload", ""))
                buffers = _arraybuffers_to_bytes(self._browser, getattr(data, "buffers", None))
                if conn is not None:
                    conn._deliver_message(payload, buffers)
                return
            if msg_type == "wc_peer_request" and conn is not None:
                raw_req_id = getattr(data, "req_id", None)
                if isinstance(raw_req_id, bool) or not isinstance(raw_req_id, int):
                    return
                raw_script = getattr(data, "script", None)
                script = None if raw_script is None or _is_js_none(self._browser, raw_script) else str(raw_script)
                raw_cfg = getattr(data, "config", None)
                cfg_map: Mapping[str, Any] | None = None
                if raw_cfg is not None and not _is_js_none(self._browser, raw_cfg):
                    if isinstance(raw_cfg, Mapping):
                        cfg_map = dict(raw_cfg)
                    elif hasattr(raw_cfg, "to_py"):
                        py_cfg = raw_cfg.to_py()
                        if isinstance(py_cfg, Mapping):
                            cfg_map = dict(py_cfg)
                conn._deliver_peer_request(
                    PeerChannelRequest(
                        req_id=raw_req_id,
                        target=str(getattr(data, "target", "") or ""),
                        shared=bool(getattr(data, "shared", True)),
                        script=script,
                        entrypoint=str(getattr(data, "entrypoint", "") or ""),
                        config=cfg_map,
                        inherit_config=bool(getattr(data, "inherit_config", True)),
                    )
                )
                return
            if msg_type == "wc_peer_release" and conn is not None:
                raw_lease = getattr(data, "lease_id", None)
                if isinstance(raw_lease, str) and raw_lease:
                    conn._deliver_peer_release(raw_lease)

        async def _await_py_worker_ready() -> None:
            try:
                await py_worker.ready
            except asyncio.CancelledError:
                raise
            except Exception as err:
                if not worker_ready_future.done():
                    worker_ready_future.set_exception(err)
            else:
                if not worker_ready_future.done():
                    worker_ready_future.set_result(None)

        def _consume_ready_task(task: asyncio.Task[None]) -> None:
            if not task.cancelled():
                with contextlib.suppress(BaseException):
                    task.exception()

        try:
            try:
                err_proxy = ffi.create_proxy(_on_worker_error)
                proxies.append(err_proxy)
                msg_err_proxy = ffi.create_proxy(_on_message_error)
                proxies.append(msg_err_proxy)
                msg_proxy = ffi.create_proxy(_on_port_message)
                proxies.append(msg_proxy)

                py_worker.onerror = err_proxy
                port1.onmessageerror = msg_err_proxy
                port1.onmessage = msg_proxy
                port1.start()

                conn = BrowserWorkerConnection(self._browser, py_worker, port1, proxies)

                worker_ready_task = loop.create_task(_await_py_worker_ready())
                worker_ready_task.add_done_callback(_consume_ready_task)
                await worker_ready_future
                py_worker.postMessage(
                    ffi.to_js(
                        {"type": "wc_init", "name": worker.name}, dict_converter=self._browser.Object.fromEntries
                    ),
                    ffi.to_js([port2]),
                )
                port2_transferred = True
                await ready_future
                connected = True
            except WebComPyException:
                raise
            except Exception as err:
                raise WebComPyException(f"Failed to spawn WebWorker {worker.name!r}: {err}") from err
        finally:
            if not connected:
                _cleanup_on_failure()

        return conn

    def bridge_peer(
        self,
        caller: WorkerConnection,
        target: WorkerConnection,
        *,
        req_id: int,
        lease_id: str | None = None,
    ) -> None:
        """Allocate a ``MessageChannel`` and transfer endpoints to ``target`` and ``caller``.

        Args:
            caller: Connected :class:`BrowserWorkerConnection` for the caller worker.
            target: Connected :class:`BrowserWorkerConnection` for the target worker.
            req_id: Request correlation identifier from ``caller``.
            lease_id: Optional lease identifier for dedicated peer sessions.

        Raises:
            WebComPyException: If either connection is not a ready
                :class:`BrowserWorkerConnection` or port transfer fails.

        """
        if not isinstance(caller, BrowserWorkerConnection) or not isinstance(target, BrowserWorkerConnection):
            raise WebComPyException("BrowserWorkerPort.bridge_peer requires BrowserWorkerConnection instances")
        if not caller.ready or not target.ready:
            raise WebComPyException("Peer bridge requires ready caller and target connections")
        channel = self._browser.MessageChannel.new()
        port1 = channel.port1
        port2 = channel.port2
        port2_transferred = False

        def _cleanup_ports() -> None:
            if port2_transferred:
                with contextlib.suppress(Exception):
                    ffi = self._browser.pyscript.ffi
                    port1.postMessage(
                        ffi.to_js({"type": "wc_peer_close"}, dict_converter=self._browser.Object.fromEntries)
                    )
            else:
                with contextlib.suppress(Exception):
                    port2.close()
            with contextlib.suppress(Exception):
                port1.close()

        try:
            target._post_control({"type": "wc_peer_attach"}, transfer=[port2])
            port2_transferred = True
            caller._post_control(
                {"type": "wc_peer_ready", "req_id": req_id, "lease_id": lease_id},
                transfer=[port1],
            )
        except WebComPyException:
            _cleanup_ports()
            raise
        except Exception as err:
            _cleanup_ports()
            raise WebComPyException(f"Failed to bridge peer channel: {err}") from err
