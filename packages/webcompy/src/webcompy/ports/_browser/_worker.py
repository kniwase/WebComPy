"""Browser Web Worker port implemented on PyScript ``PyWorker`` and ``MessageChannel``."""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._worker import WorkerConnection, WorkerDescriptor, WorkerPort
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


def _arraybuffers_to_bytes(js_browser: Any, raw_buffers: Any) -> tuple[bytes, ...]:
    if raw_buffers is None:
        return ()
    result: list[bytes] = []
    for item in raw_buffers:
        view = js_browser.Uint8Array.new(item)
        if hasattr(view, "to_bytes"):
            result.append(view.to_bytes())
        else:
            result.append(bytes(int(view[i]) for i in range(int(view.length))))
    return tuple(result)


def _normalize_worker_config(js_browser: Any, raw_config: Mapping[str, Any] | None) -> dict[str, Any]:
    if raw_config is not None:
        base: dict[str, Any] = dict(raw_config)
    else:
        base = {}
        py_script = js_browser.document.querySelector('script[type="py"][config]')
        if py_script is not None:
            attr = py_script.getAttribute("config")
            if isinstance(attr, str) and attr.strip():
                base = dict(json.loads(attr))

    origin = str(js_browser.window.location.origin).rstrip("/")

    def _abs_url(url: str) -> str:
        return f"{origin}{url}" if url.startswith("/") else url

    cfg: dict[str, Any] = {}
    for key, value in base.items():
        if key in ("interpreter", "lockFileURL") and isinstance(value, str):
            cfg[key] = _abs_url(value)
        elif key == "packages" and isinstance(value, (list, tuple)):
            cfg[key] = [_abs_url(str(pkg)) for pkg in value]
        elif key == "files" and isinstance(value, Mapping):
            cfg[key] = {_abs_url(str(src)): str(dst) for src, dst in value.items()}
        else:
            cfg[key] = value

    cfg.setdefault("sync_main_only", True)
    cfg.setdefault("experimental_create_proxy", "auto")
    return cfg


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
        self._pending_messages: list[tuple[str, tuple[bytes, ...]]] = []
        self._pending_errors: list[Exception] = []

    @property
    def ready(self) -> bool:
        """Whether the channel is connected and accepting messages."""
        return self._ready and not self._closed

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

    def _close_sync(self) -> None:
        """Synchronously detach JS handlers, destroy proxies, and terminate the worker."""
        if self._closed:
            return
        self._closed = True
        self._ready = False
        self._pending_messages.clear()
        self._pending_errors.clear()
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
        meta = self._browser.document.querySelector('meta[name="webcompy-workers"]')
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

        Args:
            worker: Worker descriptor providing ``name``, optional ``script``,
                and ``config``.

        Returns:
            Connected :class:`BrowserWorkerConnection`.

        Raises:
            WebComPyException: If the worker script URL cannot be resolved or
                worker initialization fails.

        """
        raw_script = self._resolve_worker_script_url(worker)
        if not raw_script:
            raise WebComPyException(f"WebWorker {worker.name!r} requires a script URL in the browser")
        script_url = str(self._browser.window.URL.new(raw_script, str(self._browser.window.location.href)).href)
        cfg = _normalize_worker_config(self._browser, worker.config)
        ffi = self._browser.pyscript.ffi
        py_worker = self._browser.pyscript.PyWorker(  # type: ignore[attr-defined]
            script_url,
            type="pyodide",
            config=ffi.to_js(cfg, dict_converter=self._browser.Object.fromEntries),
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
