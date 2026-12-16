"""Asynchronous IndexedDB persistence composables and port helpers."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable, Coroutine
from typing import Any, Generic, TypeVar, cast, overload

from webcompy import logging
from webcompy.aio._aio import _aio_run_task
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di._scope import _active_di_scope, _get_app_di_scope
from webcompy.exception import WebComPyException
from webcompy.hydration._codec import decode as _codec_decode
from webcompy.hydration._codec import encode as _codec_encode
from webcompy.ports._async_scheduler import AsyncSchedulerPort
from webcompy.ports._indexed_db import IndexedDBPort, StorageQuotaError
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, INDEXED_DB_PORT_KEY
from webcompy.signal import ReadonlySignal, Signal, use_readonly_signal
from webcompy.signal._composable import _validate_factory
from webcompy.signal._graph import consumer_destroy

T = TypeVar("T")


def _resolve_default(default: T | Callable[[], T]) -> T:
    if callable(default):
        return cast("Callable[[], T]", default)()
    return cast("T", default)


def _default_encode(value: Any) -> bytes:
    return json.dumps(_codec_encode(value), separators=(",", ":")).encode("utf-8")


def _default_decode(raw: bytes) -> Any:
    return _codec_decode(json.loads(raw.decode("utf-8")))


def get_indexed_db_port() -> IndexedDBPort:
    """Resolve the active :class:`~webcompy.ports.IndexedDBPort` from DI.

    Returns:
        The :class:`~webcompy.ports.IndexedDBPort` bound to the active
        ``DIScope`` (main thread, App Worker, Compute Worker, server, or test).

    Raises:
        WebComPyException: If no DI scope is active or no ``IndexedDBPort`` is
            registered in the active scope hierarchy.

    """
    scope = _active_di_scope.get(None) or _get_app_di_scope()
    if scope is None:
        raise WebComPyException("No active DI scope to resolve IndexedDBPort")
    port = scope.inject(INDEXED_DB_PORT_KEY, default=None)
    if port is None:
        raise WebComPyException("INDEXED_DB_PORT_KEY is not registered in the active DI scope")
    return port


class IndexedDBState(Generic[T]):
    """Reactive handle managing an IndexedDB-backed value and its I/O state.

    Args:
        value: Writable :class:`~webcompy.signal.Signal` holding the current
            in-memory value.
        ready: Read-only signal tracking whether the initial load has
            completed.
        saving: Read-only signal tracking whether a persistence write is in
            flight.
        error: Read-only signal holding the most recent storage or codec
            exception, or ``None`` when healthy.
        save_fn: Coroutine factory persisting the current value immediately.
        remove_fn: Coroutine factory deleting the stored key and resetting to
            the default value.
        reload_fn: Coroutine factory re-reading the stored key from IndexedDB.

    Attributes:
        value: Writable :class:`~webcompy.signal.Signal` holding the current
            in-memory value.
        ready: Read-only signal indicating whether the initial load has
            completed (always ``False`` during SSR/no-op renders).
        saving: Read-only signal indicating whether a persistence write is
            currently in flight.
        error: Read-only signal holding the most recent storage or codec
            exception, or ``None`` when healthy.

    """

    def __init__(
        self,
        *,
        value: Signal[T],
        ready: ReadonlySignal[bool],
        saving: ReadonlySignal[bool],
        error: ReadonlySignal[Exception | None],
        save_fn: Callable[[], Coroutine[Any, Any, None]],
        remove_fn: Callable[[], Coroutine[Any, Any, None]],
        reload_fn: Callable[[], Coroutine[Any, Any, None]],
    ) -> None:
        self.value: Signal[T] = value
        self.ready: ReadonlySignal[bool] = ready
        self.saving: ReadonlySignal[bool] = saving
        self.error: ReadonlySignal[Exception | None] = error
        self._save_fn = save_fn
        self._remove_fn = remove_fn
        self._reload_fn = reload_fn

    async def save(self) -> None:
        """Persist the current :attr:`value` to IndexedDB immediately."""
        await self._save_fn()

    async def remove(self) -> None:
        """Delete the stored entry from IndexedDB and reset :attr:`value` to ``default``."""
        await self._remove_fn()

    async def reload(self) -> None:
        """Re-read the stored entry from IndexedDB and update :attr:`value`."""
        await self._reload_fn()


@overload
def use_indexed_db(
    key: str,
    default: Callable[[], T],
    *,
    auto_save: bool = True,
    encode: Callable[[T], bytes] | None = None,
    decode: Callable[[bytes], T] | None = None,
) -> IndexedDBState[T]: ...


@overload
def use_indexed_db(
    key: str,
    default: T,
    *,
    auto_save: bool = True,
    encode: Callable[[T], bytes] | None = None,
    decode: Callable[[bytes], T] | None = None,
) -> IndexedDBState[T]: ...


def use_indexed_db(
    key: str,
    default: T | Callable[[], T],
    *,
    auto_save: bool = True,
    encode: Callable[[T], bytes] | None = None,
    decode: Callable[[bytes], T] | None = None,
) -> IndexedDBState[T]:
    """Create a race-safe reactive state handle backed by IndexedDB.

    Resolves :class:`~webcompy.ports.IndexedDBPort` from the active DI scope
    and schedules background reads/writes with ``render=False`` on
    :class:`~webcompy.ports.AsyncSchedulerPort` so SSR/hydration reveal is
    never blocked.

    Args:
        key: Storage key name in the IndexedDB ObjectStore.
        default: Initial value used when ``key`` is absent or during SSR, or a
            zero-argument factory producing it.
        auto_save: When ``True``, mutations to ``state.value.value`` are
            coalesced and persisted automatically in a serialized write loop.
        encode: Optional custom serializer ``(value) -> bytes``. Must be
            paired with ``decode``.
        decode: Optional custom deserializer ``(bytes) -> value``. Must be
            paired with ``encode``.

    Returns:
        An :class:`IndexedDBState` handle exposing ``value``, ``ready``,
        ``saving``, ``error``, ``save()``, ``remove()``, and ``reload()``.

    Raises:
        ValueError: If only one of ``encode`` or ``decode`` is supplied.

    """
    if (encode is None) != (decode is None):
        raise ValueError("encode and decode must either both be provided or both be omitted")
    if callable(default):
        _validate_factory(default)

    encode_fn: Callable[[T], bytes] = encode if encode is not None else _default_encode
    decode_fn: Callable[[bytes], T] = decode if decode is not None else _default_decode

    sig: Signal[T] = Signal(_resolve_default(default))
    ready_sig, set_ready = use_readonly_signal(False)
    saving_sig, set_saving = use_readonly_signal(False)
    error_sig, set_error = use_readonly_signal(cast("Exception | None", None))

    scope = _active_di_scope.get(None) or _get_app_di_scope()
    port: IndexedDBPort | None = scope.inject(INDEXED_DB_PORT_KEY, default=None) if scope is not None else None

    if port is None or port.noop:
        if port is None:
            logging.warning(
                f"webcompy storage: use_indexed_db({key!r}) called without an active IndexedDBPort in DI scope; "
                "falling back to in-memory state"
            )

        async def _noop_async() -> None:
            return None

        return IndexedDBState(
            value=sig,
            ready=ready_sig,
            saving=saving_sig,
            error=error_sig,
            save_fn=_noop_async,
            remove_fn=_noop_async,
            reload_fn=_noop_async,
        )

    scheduler: AsyncSchedulerPort | None = (
        scope.inject(ASYNC_SCHEDULER_PORT_KEY, default=None) if scope is not None else None
    )

    def _schedule(coro: Coroutine[Any, Any, Any]) -> asyncio.Task[Any] | None:
        if scheduler is not None:
            return scheduler.schedule(coro, render=False)
        task = _aio_run_task(coro)
        if task is None:
            coro.close()
        return task

    mutation_gen = 0
    write_gen = 0
    applying_external = False
    dirty_pending = False
    draining = False
    drain_done: asyncio.Event | None = None
    pending_value: T = sig.value
    write_task: asyncio.Task[Any] | None = None
    destroyed = False

    def _set_external(new_value: T) -> None:
        nonlocal applying_external
        applying_external = True
        try:
            sig.value = new_value
        finally:
            applying_external = False

    async def _drain_writes() -> None:
        nonlocal dirty_pending, draining, drain_done, write_task
        if draining:
            return
        draining = True
        event = asyncio.Event()
        drain_done = event
        current_task = asyncio.current_task()
        try:
            while dirty_pending:
                dirty_pending = False
                snapshot = pending_value
                set_saving(True)
                try:
                    payload = encode_fn(snapshot)
                    await port.put(key, payload)
                    set_error(None)
                except Exception as exc:
                    logging.warning(f"webcompy storage: failed to save IndexedDB key {key!r}: {exc}")
                    set_error(exc)
                finally:
                    set_saving(False)
        finally:
            draining = False
            event.set()
            if drain_done is event:
                drain_done = None
            if write_task is current_task:
                write_task = None

    def _ensure_write_loop() -> asyncio.Task[Any] | None:
        nonlocal dirty_pending, write_task
        dirty_pending = True
        if draining:
            return write_task
        if write_task is None or write_task.done():
            write_task = _schedule(_drain_writes())
        return write_task

    async def _flush_pending_writes() -> None:
        nonlocal write_task
        while draining or dirty_pending:
            if draining and drain_done is not None:
                await drain_done.wait()
            elif dirty_pending:
                if write_task is not None and not write_task.done() and isinstance(write_task, asyncio.Task):
                    await write_task
                else:
                    if write_task is not None and not isinstance(write_task, asyncio.Task):
                        write_task = None
                    await _drain_writes()

    def _on_value_change(_new_val: Any) -> None:
        nonlocal mutation_gen, pending_value, write_gen
        if applying_external or destroyed:
            return
        mutation_gen += 1
        write_gen += 1
        pending_value = sig.value
        if auto_save:
            _ensure_write_loop()

    consumer = sig.on_after_updating(_on_value_change)

    def _on_destroy() -> None:
        nonlocal destroyed
        destroyed = True
        consumer_destroy(consumer)

    _register_before_destroy_chained(_on_destroy)

    initial_gen = mutation_gen

    async def _initial_load() -> None:
        try:
            raw = await port.get(key)
            if mutation_gen != initial_gen:
                return
            if raw is not None:
                try:
                    decoded = decode_fn(raw)
                except Exception as exc:
                    logging.warning(f"webcompy storage: ignoring corrupted IndexedDB payload for key {key!r}: {exc}")
                    set_error(exc)
                    return
                _set_external(decoded)
            set_error(None)
        except Exception as exc:
            logging.warning(f"webcompy storage: failed to read IndexedDB key {key!r}: {exc}")
            set_error(exc)
        finally:
            set_ready(True)

    async def _save() -> None:
        nonlocal dirty_pending, mutation_gen, pending_value, write_gen
        mutation_gen += 1
        write_gen += 1
        pending_value = sig.value
        dirty_pending = True
        await _flush_pending_writes()

    async def _remove() -> None:
        nonlocal dirty_pending, draining, drain_done, mutation_gen, write_task
        dirty_pending = False
        mutation_gen += 1
        remove_gen = mutation_gen
        remove_write_gen = write_gen
        while draining and drain_done is not None:
            await drain_done.wait()
        if write_task is not None and not write_task.done() and isinstance(write_task, asyncio.Task):
            await write_task
        elif write_task is not None and not isinstance(write_task, asyncio.Task):
            write_task = None
        while draining and drain_done is not None:
            await drain_done.wait()
        if write_gen == remove_write_gen:
            dirty_pending = False
        draining = True
        event = asyncio.Event()
        drain_done = event
        try:
            try:
                await port.delete(key)
                set_error(None)
            except Exception as exc:
                logging.warning(f"webcompy storage: failed to remove IndexedDB key {key!r}: {exc}")
                set_error(exc)
            if mutation_gen == remove_gen:
                _set_external(_resolve_default(default))
        finally:
            draining = False
            event.set()
            if drain_done is event:
                drain_done = None
        if write_gen != remove_write_gen and auto_save and not destroyed:
            _ensure_write_loop()

    async def _reload() -> None:
        await _flush_pending_writes()
        reload_gen = mutation_gen
        try:
            raw = await port.get(key)
            if mutation_gen != reload_gen:
                return
            if raw is None:
                _set_external(_resolve_default(default))
                set_error(None)
                return
            try:
                decoded = decode_fn(raw)
            except Exception as exc:
                logging.warning(f"webcompy storage: ignoring corrupted IndexedDB payload for key {key!r}: {exc}")
                set_error(exc)
                return
            _set_external(decoded)
            set_error(None)
        except Exception as exc:
            logging.warning(f"webcompy storage: failed to reload IndexedDB key {key!r}: {exc}")
            set_error(exc)

    _schedule(_initial_load())

    return IndexedDBState(
        value=sig,
        ready=ready_sig,
        saving=saving_sig,
        error=error_sig,
        save_fn=_save,
        remove_fn=_remove,
        reload_fn=_reload,
    )


__all__ = [
    "IndexedDBState",
    "StorageQuotaError",
    "get_indexed_db_port",
    "use_indexed_db",
]
