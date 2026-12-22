"""Browser Web Worker port implemented on ``WorkerHost`` and ``MessageChannel``."""

from __future__ import annotations

import contextlib
import json
from collections.abc import Callable, Mapping, Sequence
from importlib import import_module
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._browser._raw import is_js_none, to_js_object
from webcompy.ports._worker import PeerChannelRequest, WorkerConnection, WorkerDescriptor, WorkerPort
from webcompy.utils._environment import IS_BROWSER_MAIN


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
    if is_js_none(value):
        return True
    undef = getattr(js_browser, "undefined", None)
    return undef is not None and value is undef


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


def _interpreter_to_index_url(value: str) -> str:
    stripped = value.strip()
    if stripped.endswith("pyodide.mjs"):
        stripped = stripped[: -len("pyodide.mjs")]
    return stripped if not stripped or stripped.endswith("/") else f"{stripped}/"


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
        if key in ("interpreter", "index_url", "lockFileURL", "lockfile_url", "version"):
            if value is None:
                normalized[key] = None
            elif isinstance(value, str):
                abs_val = _abs_url(value, origin)
                normalized[key] = abs_val
                if key == "interpreter" and "index_url" not in raw:
                    normalized["index_url"] = _interpreter_to_index_url(abs_val)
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
                    norm_key = _abs_url(str(sub_key), origin)
                    if sub_val is None:
                        norm_js[norm_key] = None
                    elif isinstance(sub_val, Mapping):
                        norm_js[norm_key] = {_abs_url(str(src), origin): mod for src, mod in sub_val.items()}
                    else:
                        norm_js[norm_key] = sub_val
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
    normalized: bool = False,
) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for raw_layer in layers:
        layer = raw_layer if normalized else _normalize_config_layer(raw_layer, origin, worker_name=worker_name)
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
            elif key in ("lockfile_url", "lockFileURL"):
                other_key = "lockFileURL" if key == "lockfile_url" else "lockfile_url"
                merged.pop(other_key, None)
                if value is None:
                    merged.pop(key, None)
                else:
                    merged[key] = value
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
        js_worker = getattr(py_worker, "worker", py_worker)
        js_worker.onerror = None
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
        ffi = import_module("pyodide.ffi")
        js_msg = to_js_object(dict(msg))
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
        ffi = import_module("pyodide.ffi")
        js_buffers = [_bytes_to_arraybuffer(self._browser, ffi.to_js, b) for b in buffers]
        msg_dict: dict[str, Any] = {"type": "wc_rpc", "payload": payload}
        if js_buffers:
            msg_dict["buffers"] = js_buffers
        js_msg = to_js_object(msg_dict)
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
        """Close the ``MessagePort`` channel and terminate the worker."""
        self._close_sync()


class BrowserWorkerPort(WorkerPort):
    """Browser ``WorkerPort`` spawning workers via the host runtime ``WorkerHost``."""

    def __init__(self) -> None:
        if not IS_BROWSER_MAIN:
            raise WebComPyException("BrowserWorkerPort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser

    def _resolve_worker_script_url(self, worker: WorkerDescriptor) -> str:
        explicit = worker.script.strip() if isinstance(worker.script, str) else ""
        if explicit:
            return explicit
        meta = _query_selector(self._browser, 'meta[name="webcompy-workers"]')
        if meta is None:
            return ""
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
        if resolved is None:
            return ""
        if not isinstance(resolved, str) or not resolved.strip():
            raise WebComPyException(
                f"WebWorker {worker.name!r} cannot resolve script URL: "
                'worker entry was not found in <meta name="webcompy-workers">.'
            )
        return resolved.strip()

    def _read_page_index_url(self) -> str:
        manifest_el = _query_selector(self._browser, "#wc-manifest")
        if manifest_el is not None:
            text = getattr(manifest_el, "textContent", None)
            if isinstance(text, str) and text.strip():
                with contextlib.suppress(ValueError, TypeError):
                    parsed = json.loads(text)
                    pyodide_cfg = parsed.get("pyodide") if isinstance(parsed, Mapping) else None
                    index_url = pyodide_cfg.get("index_url") if isinstance(pyodide_cfg, Mapping) else None
                    if isinstance(index_url, str) and index_url.strip():
                        return index_url.strip()
        return str(self._browser.window.location.origin).rstrip("/") + "/"

    def _has_manifest_worker_entry(self, worker_name: str) -> bool:
        manifest_el = _query_selector(self._browser, "#wc-manifest")
        if manifest_el is None:
            return False
        text = getattr(manifest_el, "textContent", None)
        if not isinstance(text, str) or not text.strip():
            return False
        with contextlib.suppress(ValueError, TypeError):
            parsed = json.loads(text)
            workers = parsed.get("workers") if isinstance(parsed, Mapping) else None
            entries = workers.get("entries") if isinstance(workers, Mapping) else None
            if isinstance(entries, Mapping):
                entry = entries.get(worker_name)
                return isinstance(entry, Mapping) and bool(
                    entry.get("script_url")
                    or entry.get("entrypoint")
                    or (entry.get("runtime") == "js" and entry.get("entry_url"))
                )
        return False

    async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection:
        """Spawn a Web Worker via ``globalThis.__webcompy_host__.workerHost``.

        Uses ``worker.script`` directly when non-empty, or lets the host
        runtime resolve ``worker.name`` from ``#wc-manifest`` (falling back to
        ``<meta name="webcompy-workers">`` when present). When
        ``inherit_config`` is ``False``, passes an explicit isolated
        ``pyodide`` configuration so main-thread packages and archives are not
        inherited.

        Args:
            worker: Worker descriptor providing ``name``, optional ``script``,
                optional ``entrypoint`` (forwarded when neither ``script`` nor
                a manifest entry provides one), ``config``, and optional
                ``inherit_config``.

        Returns:
            Connected :class:`BrowserWorkerConnection`.

        Raises:
            WebComPyException: If the host runtime worker bridge is missing,
                configuration is invalid, a compute worker has no resolvable
                script URL or entrypoint, or spawning fails.

        """
        host = getattr(getattr(self._browser, "globalThis", None), "__webcompy_host__", None)
        worker_host = getattr(host, "workerHost", None) if host is not None else None
        if worker_host is None or not callable(getattr(worker_host, "spawn", None)):
            raise WebComPyException(
                "BrowserWorkerPort requires WebComPy's TypeScript host runtime "
                "(globalThis.__webcompy_host__.workerHost)."
            )

        inherit_config = getattr(worker, "inherit_config", True)
        if not isinstance(inherit_config, bool):
            raise WebComPyException(f"WebWorker {worker.name!r} inherit_config must be a bool")

        raw_script = self._resolve_worker_script_url(worker)
        has_manifest_entry = self._has_manifest_worker_entry(worker.name)
        raw_entrypoint = str(getattr(worker, "entrypoint", "") or "").strip()
        origin = str(self._browser.window.location.origin).rstrip("/")
        spawn_opts: dict[str, Any] = {
            "name": worker.name,
            "role": "executor" if worker.name == "__webcompy_executor__" else "compute",
        }
        if raw_script:
            spawn_opts["script_url"] = str(
                self._browser.window.URL.new(raw_script, str(self._browser.window.location.href)).href
            )
        elif raw_entrypoint and not has_manifest_entry:
            spawn_opts["entrypoint"] = raw_entrypoint
        elif spawn_opts["role"] != "executor" and not has_manifest_entry:
            raise WebComPyException(
                f"WebWorker {worker.name!r} cannot resolve script URL or entrypoint: "
                'neither #wc-manifest nor <meta name="webcompy-workers"> provides an entry.'
            )

        if inherit_config:
            meta_config = _read_worker_config_meta(self._browser, worker.name)
            layers: list[Mapping[str, Any]] = []
            if meta_config is not None:
                layers.append(meta_config)
            if worker.config is not None:
                layers.append(worker.config)
            if layers:
                norm_layers = [
                    _normalize_config_layer(raw_layer, origin, worker_name=worker.name) for raw_layer in layers
                ]
                merged_cfg = _merge_config_layers(norm_layers, origin, worker_name=worker.name, normalized=True)
                if "index_url" not in merged_cfg:
                    interp = merged_cfg.get("interpreter")
                    if isinstance(interp, str) and interp.strip():
                        merged_cfg["index_url"] = _interpreter_to_index_url(interp)
                lockfile_cleared: bool | None = None
                packages_cleared = False
                packages_reset_base = False
                files_cleared = False
                files_reset_base = False
                file_tombstones: set[str] = set()
                js_modules_cleared = False
                js_modules_reset_base = False
                js_module_tombstones: set[str] = set()
                for layer in norm_layers:
                    if "lockfile_url" in layer or "lockFileURL" in layer:
                        raw_lock = layer["lockfile_url"] if "lockfile_url" in layer else layer["lockFileURL"]
                        lockfile_cleared = raw_lock is None
                    if "packages" in layer:
                        if layer["packages"] is None:
                            packages_cleared = True
                            packages_reset_base = True
                        else:
                            packages_cleared = False
                    if "files" in layer:
                        raw_files = layer["files"]
                        if raw_files is None:
                            files_cleared = True
                            files_reset_base = True
                            file_tombstones.clear()
                        elif isinstance(raw_files, Mapping):
                            files_cleared = False
                            if not files_reset_base:
                                for src, dst in raw_files.items():
                                    if dst is None:
                                        file_tombstones.add(src)
                                    else:
                                        file_tombstones.discard(src)
                    if "js_modules" in layer:
                        raw_js = layer["js_modules"]
                        if raw_js is None:
                            js_modules_cleared = True
                            js_modules_reset_base = True
                            js_module_tombstones.clear()
                        elif isinstance(raw_js, Mapping):
                            js_modules_cleared = False
                            if not js_modules_reset_base:
                                for mod_key, mod_val in raw_js.items():
                                    if mod_val is None:
                                        js_module_tombstones.add(mod_key)
                                    else:
                                        js_module_tombstones.discard(mod_key)
                reset_fields: list[str] = []
                if lockfile_cleared:
                    merged_cfg["lockfile_url"] = None
                if packages_cleared or (packages_reset_base and "packages" not in merged_cfg):
                    merged_cfg["packages"] = None
                elif packages_reset_base:
                    reset_fields.append("packages")
                if files_cleared or (files_reset_base and not merged_cfg.get("files")):
                    merged_cfg["files"] = None
                elif files_reset_base:
                    reset_fields.append("files")
                elif file_tombstones:
                    merged_files = dict(merged_cfg.get("files", {}))
                    for src in file_tombstones:
                        merged_files[src] = None
                    merged_cfg["files"] = merged_files
                if js_modules_cleared or (js_modules_reset_base and not merged_cfg.get("js_modules")):
                    merged_cfg["js_modules"] = None
                elif js_modules_reset_base:
                    reset_fields.append("js_modules")
                elif js_module_tombstones:
                    merged_js = dict(merged_cfg.get("js_modules", {}))
                    for mod_key in js_module_tombstones:
                        merged_js[mod_key] = None
                    merged_cfg["js_modules"] = merged_js
                spawn_opts["config"] = merged_cfg
                if reset_fields:
                    spawn_opts["reset_fields"] = reset_fields
        else:
            iso_cfg = _normalize_worker_config(
                self._browser,
                worker.config,
                inherit_config=False,
                worker_name=worker.name,
            )
            iso_interp = iso_cfg.get("interpreter")
            iso_pyodide: dict[str, Any] = {
                "index_url": iso_cfg.get("index_url")
                or (
                    _interpreter_to_index_url(iso_interp)
                    if isinstance(iso_interp, str) and iso_interp.strip()
                    else self._read_page_index_url()
                ),
            }
            if iso_cfg.get("lockFileURL"):
                iso_pyodide["lockfile_url"] = iso_cfg["lockFileURL"]
            elif iso_cfg.get("lockfile_url"):
                iso_pyodide["lockfile_url"] = iso_cfg["lockfile_url"]
            if iso_cfg.get("packages"):
                iso_pyodide["packages"] = list(iso_cfg["packages"])
            if iso_cfg.get("files"):
                iso_pyodide["files"] = {
                    src: (dst[:-2] if isinstance(dst, str) and dst.endswith("/*") else dst)
                    for src, dst in iso_cfg["files"].items()
                }
            if iso_cfg.get("js_modules"):
                iso_pyodide["js_modules"] = iso_cfg["js_modules"]
            spawn_opts["pyodide"] = iso_pyodide

        try:
            handle = await worker_host.spawn(to_js_object(spawn_opts))
        except WebComPyException:
            raise
        except Exception as err:
            raise WebComPyException(f"Failed to spawn WebWorker {worker.name!r}: {err}") from err

        port1 = handle.port
        js_worker = handle.worker
        ffi = import_module("pyodide.ffi")
        proxies: list[Any] = []
        conn = BrowserWorkerConnection(self._browser, handle, port1, proxies)

        def _on_worker_error(event: Any) -> None:
            msg = getattr(event, "message", None) or getattr(event, "error", None) or str(event)
            conn._deliver_error(WebComPyException(f"WebWorker {worker.name!r} error: {msg}"))

        def _on_message_error(_event: Any) -> None:
            conn._deliver_error(WebComPyException(f"WebWorker {worker.name!r} message serialization error"))

        def _on_port_message(event: Any) -> None:
            data = event.data
            msg_type = getattr(data, "type", None)
            if msg_type == "wc_error":
                err_msg = str(getattr(data, "error", "Worker runtime error"))
                conn._deliver_error(WebComPyException(err_msg))
                return
            if msg_type == "wc_rpc":
                payload = str(getattr(data, "payload", ""))
                buffers = _arraybuffers_to_bytes(self._browser, getattr(data, "buffers", None))
                conn._deliver_message(payload, buffers)
                return
            if msg_type == "wc_peer_request":
                raw_req_id = getattr(data, "req_id", None)
                if isinstance(raw_req_id, bool) or not isinstance(raw_req_id, int):
                    return
                raw_script_val = getattr(data, "script", None)
                script = (
                    None
                    if raw_script_val is None or _is_js_none(self._browser, raw_script_val)
                    else str(raw_script_val)
                )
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
            if msg_type == "wc_peer_release":
                raw_lease = getattr(data, "lease_id", None)
                if isinstance(raw_lease, str) and raw_lease:
                    conn._deliver_peer_release(raw_lease)

        try:
            err_proxy = ffi.create_proxy(_on_worker_error)
            proxies.append(err_proxy)
            msg_err_proxy = ffi.create_proxy(_on_message_error)
            proxies.append(msg_err_proxy)
            msg_proxy = ffi.create_proxy(_on_port_message)
            proxies.append(msg_proxy)

            js_worker.onerror = err_proxy
            port1.onmessageerror = msg_err_proxy
            port1.onmessage = msg_proxy
            port1.start()
        except Exception as err:
            conn._close_sync()
            raise WebComPyException(f"Failed to attach handlers to WebWorker {worker.name!r}: {err}") from err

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
                    port1.postMessage(to_js_object({"type": "wc_peer_close"}))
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
