"""Control-channel transport abstractions for worker-hosted WebComPy apps."""

from __future__ import annotations

import asyncio
import contextlib
import itertools
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, cast

from webcompy.exception import WebComPyException
from webcompy.ports._remote._protocol import decode_patch_jsonl
from webcompy.ports._worker import WorkerConnection, WorkerDescriptor, WorkerPort


def _convert_js_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (str, bytes, int, float, bool)):
        return value
    if type(value).__name__ in ("JsNull", "JsUndefined"):
        return None
    to_py = getattr(value, "to_py", None)
    if callable(to_py):
        try:
            converted = to_py()
        except Exception:
            return value
        if isinstance(converted, dict):
            return {str(k): _convert_js_value(v) for k, v in converted.items()}
        if isinstance(converted, list):
            return [_convert_js_value(v) for v in converted]
        return converted
    if isinstance(value, Mapping):
        return {str(k): _convert_js_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_convert_js_value(v) for v in value]
    try:
        if str(value) == "jsnull":
            return None
    except Exception:
        pass
    return value


@dataclass(frozen=True)
class _BrokerWorkerDescriptor:
    name: str
    script: str | None = None
    entrypoint: str = ""
    config: Mapping[str, Any] | None = None
    inherit_config: bool = True


class RemoteTransport(Protocol):
    """Bidirectional control transport between an App Worker and host renderer."""

    def send_control(
        self,
        message: dict[str, Any],
        *,
        transfer: Sequence[Any] | None = None,
    ) -> None:
        """Send an outbound control envelope to the host renderer.

        Args:
            message: Control dictionary (e.g. ``patch``, ``hydrated``,
                ``wc_peer_request``).
            transfer: Optional sequence of transferable JS objects (such as
                ``ArrayBuffer`` or ``MessagePort``) passed to ``postMessage``.

        """
        ...

    def on_control(self, callback: Callable[[dict[str, Any], Any], None]) -> Callable[[], None]:
        """Register a listener invoked for each inbound control envelope.

        Args:
            callback: Callable receiving ``(message_dict, transferred)``, where
                ``transferred`` carries any accompanying transferred
                ``MessagePort`` or connection handle.

        Returns:
            Idempotent cleanup callable detaching ``callback``.

        """
        ...

    def close(self) -> None:
        """Close the transport and release attached listeners or handles."""
        ...


class MessagePortRemoteTransport:
    """Pyodide worker ``RemoteTransport`` backed by a browser ``MessagePort``.

    Args:
        port: Browser ``MessagePort`` received during worker bootstrap.
        js_mod: Optional ``js`` module override for testing or custom FFI wiring.
        to_js: Optional Pyodide ``to_js`` callable override.
        create_proxy: Optional Pyodide ``create_proxy`` callable override.

    """

    def __init__(
        self,
        port: Any,
        *,
        js_mod: Any = None,
        to_js: Any = None,
        create_proxy: Any = None,
    ) -> None:
        if js_mod is None:
            import js as _js  # type: ignore[import-not-found]

            js_mod = _js
        if to_js is None or create_proxy is None:
            from pyodide.ffi import create_proxy as _create_proxy  # type: ignore[import-not-found]
            from pyodide.ffi import to_js as _to_js  # type: ignore[import-not-found]

            if to_js is None:
                to_js = _to_js
            if create_proxy is None:
                create_proxy = _create_proxy

        self._port = port
        self._js = js_mod
        self._to_js = to_js
        self._listeners: list[Callable[[dict[str, Any], Any], None]] = []
        self._closed = False

        def _extract_raw_js_files(raw_files: Any) -> tuple[Any, ...]:
            if isinstance(raw_files, (list, tuple)):
                return tuple(raw_files)
            length = getattr(raw_files, "length", None)
            if isinstance(length, int) and not isinstance(length, bool):
                return tuple(raw_files[idx] for idx in range(length))
            try:
                return tuple(raw_files)
            except Exception:
                return ()

        def _on_message(event: Any) -> None:
            if self._closed:
                return
            raw_data = getattr(event, "data", None)
            raw_ev = getattr(raw_data, "ev", None) if raw_data is not None else None
            ev_files_raw = getattr(raw_ev, "files", None) if raw_ev is not None else None
            top_files_raw = getattr(raw_data, "files", None) if raw_data is not None else None
            preserved_ev_files = _extract_raw_js_files(ev_files_raw) if ev_files_raw is not None else None
            preserved_top_files = _extract_raw_js_files(top_files_raw) if top_files_raw is not None else None
            payload = _convert_js_value(raw_data)
            if not isinstance(payload, dict):
                return
            if preserved_ev_files is not None and isinstance(payload.get("ev"), dict):
                payload["ev"]["files"] = preserved_ev_files
            if preserved_top_files is not None:
                payload["files"] = preserved_top_files
            ports = getattr(event, "ports", None)
            transferred: Any = None
            if ports is not None:
                try:
                    length = int(getattr(ports, "length", len(ports)))
                except Exception:
                    length = 0
                if length >= 1:
                    transferred = ports[0]
            for listener in tuple(self._listeners):
                if listener in self._listeners:
                    listener(payload, transferred)

        self._msg_proxy = create_proxy(_on_message)
        self._port.onmessage = self._msg_proxy
        start = getattr(self._port, "start", None)
        if callable(start):
            start()

    def send_control(
        self,
        message: dict[str, Any],
        *,
        transfer: Sequence[Any] | None = None,
    ) -> None:
        """Serialize ``message`` to JS and post it over the underlying ``MessagePort``.

        Args:
            message: Outbound control dictionary.
            transfer: Optional sequence of transferable objects (such as
                ``ArrayBuffer``) passed as the second ``postMessage`` argument.

        Raises:
            WebComPyException: If the transport has already been closed.

        """
        if self._closed:
            raise WebComPyException("RemoteTransport is closed")
        if not transfer:
            self._port.postMessage(
                self._to_js(message, dict_converter=self._js.Object.fromEntries),
            )
            return
        transfer_items = list(transfer)
        raw_overrides: dict[str, Any] = {}
        sanitized: dict[str, Any] = {}
        for key, val in message.items():
            if any(val is item for item in transfer_items):
                raw_overrides[key] = val
                sanitized[key] = None
            else:
                sanitized[key] = val
        js_msg = self._to_js(sanitized, dict_converter=self._js.Object.fromEntries)
        for key, raw_val in raw_overrides.items():
            if isinstance(js_msg, dict):
                js_msg[key] = raw_val
            else:
                setattr(js_msg, key, raw_val)
        js_transfer = self._to_js(transfer_items)
        self._port.postMessage(js_msg, js_transfer)

    def on_control(self, callback: Callable[[dict[str, Any], Any], None]) -> Callable[[], None]:
        """Register an inbound control message listener on the port.

        Args:
            callback: Callable receiving ``(message_dict, transferred)``.

        Returns:
            Idempotent unsubscribe function removing ``callback``.

        """
        if self._closed:
            return lambda: None
        self._listeners.append(callback)

        def _unsubscribe() -> None:
            with contextlib.suppress(ValueError):
                self._listeners.remove(callback)

        return _unsubscribe

    def close(self) -> None:
        """Detach message handlers, destroy JS proxies, and close the port."""
        if self._closed:
            return
        self._closed = True
        self._listeners.clear()
        with contextlib.suppress(Exception):
            self._port.onmessage = None
        with contextlib.suppress(Exception):
            self._port.close()
        if self._msg_proxy is not None and hasattr(self._msg_proxy, "destroy"):
            with contextlib.suppress(Exception):
                self._msg_proxy.destroy()
        self._msg_proxy = None


class InMemoryRemoteTransport:
    """In-memory ``RemoteTransport`` for browserless CPython unit and integration tests.

    Records outbound control envelopes in :attr:`sent_messages` and decodes any
    ``patch`` batches into :attr:`applied_ops`.

    Attributes:
        sent_messages: Chronological list of control dicts posted by the worker side.
        applied_ops: Flattened list of validated UI IR opcode lists decoded from
            ``patch`` envelopes sent over this transport.
        closed: Whether :meth:`close` has been called.

    """

    def __init__(self) -> None:
        self.sent_messages: list[dict[str, Any]] = []
        self.sent_transfers: list[list[Any] | None] = []
        self.applied_ops: list[list[Any]] = []
        self.closed: bool = False
        self._listeners: list[Callable[[dict[str, Any], Any], None]] = []
        self._send_hooks: list[Callable[[dict[str, Any]], None]] = []

    def send_control(
        self,
        message: dict[str, Any],
        *,
        transfer: Sequence[Any] | None = None,
    ) -> None:
        """Record an outbound control envelope and decode any ``patch`` payload.

        Args:
            message: Outbound control dictionary.
            transfer: Optional sequence of transferable objects recorded onto
                ``sent_transfers``.

        Raises:
            WebComPyException: If the transport has already been closed.

        """
        if self.closed:
            raise WebComPyException("RemoteTransport is closed")
        self.sent_messages.append(message)
        self.sent_transfers.append(list(transfer) if transfer is not None else None)
        if message.get("type") == "patch":
            jsonl = str(message.get("jsonl", ""))
            if jsonl:
                self.applied_ops.extend(decode_patch_jsonl(jsonl))
        for hook in tuple(self._send_hooks):
            if hook in self._send_hooks:
                hook(message)

    def on_control(self, callback: Callable[[dict[str, Any], Any], None]) -> Callable[[], None]:
        """Register a listener invoked when :meth:`deliver` feeds a host message.

        Args:
            callback: Callable receiving ``(message_dict, transferred)``.

        Returns:
            Idempotent unsubscribe function removing ``callback``.

        """
        if self.closed:
            return lambda: None
        self._listeners.append(callback)

        def _unsubscribe() -> None:
            with contextlib.suppress(ValueError):
                self._listeners.remove(callback)

        return _unsubscribe

    def on_send(self, callback: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        """Register a synchronous hook invoked whenever :meth:`send_control` is called.

        Args:
            callback: Callable receiving each sent control message dictionary.

        Returns:
            Idempotent unsubscribe function removing ``callback``.

        """
        if self.closed:
            return lambda: None
        self._send_hooks.append(callback)

        def _unsubscribe() -> None:
            with contextlib.suppress(ValueError):
                self._send_hooks.remove(callback)

        return _unsubscribe

    def deliver(self, message: dict[str, Any], transferred: Any = None) -> None:
        """Simulate the host renderer delivering a control message to the worker.

        Args:
            message: Inbound host control envelope.
            transferred: Optional transferred endpoint or connection object.

        """
        if self.closed:
            return
        for listener in tuple(self._listeners):
            if listener in self._listeners:
                listener(message, transferred)

    def attach_worker_broker(
        self,
        worker_port: WorkerPort,
        *,
        app: Any = None,
    ) -> Callable[[], None]:
        """Broker outbound ``wc_peer_request`` / ``wc_peer_release`` calls to ``worker_port``.

        Translates App Worker peer worker requests into ``worker_port.spawn`` /
        ``_spawn_dedicated`` invocations and delivers ``wc_peer_ready`` or
        ``wc_peer_error`` back onto this transport.

        Args:
            worker_port: Host :class:`WorkerPort` (typically ``InProcessWorkerPort``).
            app: Optional owning application whose ``workers`` registry resolves
                worker targets by name when explicit descriptors are omitted.

        Returns:
            Cleanup callable cancelling pending broker tasks and detaching the hook.

        """
        lease_counter = itertools.count(1)
        leases: dict[str, WorkerConnection] = {}
        shared_conns: list[WorkerConnection] = []
        pending_tasks: set[asyncio.Task[None]] = set()
        detached = False

        def _resolve_descriptor(msg: Mapping[str, Any]) -> WorkerDescriptor:
            target = str(msg.get("target", ""))
            app_workers = getattr(app, "workers", None) if app is not None else None
            if app_workers is not None:
                found = app_workers.get(target)
                if found is not None:
                    return found
            raw_cfg = msg.get("config")
            cfg = dict(raw_cfg) if isinstance(raw_cfg, Mapping) else None
            raw_script = msg.get("script")
            return _BrokerWorkerDescriptor(
                name=target,
                script=str(raw_script) if isinstance(raw_script, str) else None,
                entrypoint=str(msg.get("entrypoint", "") or ""),
                config=cfg,
                inherit_config=bool(msg.get("inherit_config", True)),
            )

        async def _handle_request(msg: dict[str, Any]) -> None:
            raw_req_id = msg.get("req_id")
            if isinstance(raw_req_id, bool) or not isinstance(raw_req_id, int):
                return
            req_id = raw_req_id
            shared = bool(msg.get("shared", True))
            try:
                descriptor = _resolve_descriptor(msg)
                lease_id: str | None = None
                if shared:
                    conn = await worker_port.spawn(descriptor)
                    shared_conns.append(conn)
                else:
                    dedicated_spawn = getattr(worker_port, "_spawn_dedicated", None)
                    if callable(dedicated_spawn):
                        spawn_fn = cast("Callable[[WorkerDescriptor], Awaitable[WorkerConnection]]", dedicated_spawn)
                        conn = await spawn_fn(descriptor)
                    else:
                        conn = await worker_port.spawn(descriptor)
                    lease_id = f"inmem-lease-{next(lease_counter)}"
                    leases[lease_id] = conn
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.deliver({"type": "wc_peer_error", "req_id": req_id, "error": str(exc)})
                return

            if detached or self.closed:
                with contextlib.suppress(Exception):
                    await conn.close()
                return
            self.deliver({"type": "wc_peer_ready", "req_id": req_id, "lease_id": lease_id}, conn)

        def _on_send(msg: dict[str, Any]) -> None:
            if detached or self.closed:
                return
            msg_type = msg.get("type")
            if msg_type == "wc_peer_request":
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    raw_req_id = msg.get("req_id")
                    if isinstance(raw_req_id, int) and not isinstance(raw_req_id, bool):
                        self.deliver(
                            {
                                "type": "wc_peer_error",
                                "req_id": raw_req_id,
                                "error": "No active event loop available to broker peer request",
                            }
                        )
                    return
                task = loop.create_task(_handle_request(msg))
                pending_tasks.add(task)
                task.add_done_callback(pending_tasks.discard)
            elif msg_type == "wc_peer_release":
                raw_lease = msg.get("lease_id")
                if isinstance(raw_lease, str):
                    conn = leases.pop(raw_lease, None)
                    if conn is not None:
                        conn._close_sync()

        unsub = self.on_send(_on_send)

        def _cleanup() -> None:
            nonlocal detached
            if detached:
                return
            detached = True
            unsub()
            for task in list(pending_tasks):
                task.cancel()
            pending_tasks.clear()
            for conn in list(leases.values()) + shared_conns:
                with contextlib.suppress(Exception):
                    conn._close_sync()
            leases.clear()
            shared_conns.clear()

        return _cleanup

    def close(self) -> None:
        """Close the in-memory transport and discard registered listeners."""
        if self.closed:
            return
        self.closed = True
        self._listeners.clear()
        self._send_hooks.clear()


__all__: Sequence[str] = [
    "InMemoryRemoteTransport",
    "MessagePortRemoteTransport",
    "RemoteTransport",
]
