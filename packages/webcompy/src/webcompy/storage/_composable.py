"""Persistent ``Signal`` helpers backed by browser storage APIs."""

from __future__ import annotations

import contextlib
import json
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar, cast, overload

from webcompy import logging
from webcompy.di._keys import _STORAGE_SYNC_REGISTRY_KEY, _STORAGE_UNAVAILABLE_WARNED_KEY
from webcompy.di._scope import DIScope, _active_di_scope, _get_app_di_scope
from webcompy.ports._keys import STORAGE_PORT_KEY
from webcompy.ports._storage import StorageArea, StoragePort
from webcompy.signal import Signal
from webcompy.signal._composable import _validate_factory
from webcompy.utils._environment import IS_BROWSER_MAIN, is_live_client

T = TypeVar("T")


def _is_origin_null_browser() -> bool:
    if not IS_BROWSER_MAIN:
        return False
    try:
        return str(getattr(_browser_window(), "origin", "")) == "null"
    except Exception:
        return False


def _resolve_root_di_scope() -> DIScope | None:
    scope = _active_di_scope.get(None) or _get_app_di_scope()
    if scope is None:
        return None
    while scope._parent is not None and not scope._parent._disposed:
        scope = scope._parent
    if scope._disposed:
        return None
    return scope


def _is_storage_security_error(err: Exception) -> bool:
    return "SecurityError" in f"{type(err).__name__}: {err}" or _is_origin_null_browser()


def _warn_storage_unavailable(reason: str) -> None:
    scope = _resolve_root_di_scope()
    if scope is not None:
        if scope.inject(_STORAGE_UNAVAILABLE_WARNED_KEY, default=False):
            return
        scope.provide(_STORAGE_UNAVAILABLE_WARNED_KEY, True)
        logging.warning(f"webcompy storage: storage_unavailable ({reason}); falling back to in-memory Signal")
        return
    if IS_BROWSER_MAIN:
        try:
            win = _browser_window()
            if getattr(win, "__webcompy_storage_unavailable_warned__", False):
                return
            with contextlib.suppress(Exception):
                win.__webcompy_storage_unavailable_warned__ = True
        except Exception:
            pass
    logging.warning(f"webcompy storage: storage_unavailable ({reason}); falling back to in-memory Signal")


def _local_storage() -> Any:
    if _is_origin_null_browser():
        _warn_storage_unavailable("window.origin is 'null'")
        return None
    try:
        import js  # type: ignore[import-not-found]

        return js.window.localStorage
    except Exception as err:
        _warn_storage_unavailable(str(err))
        return None


def _session_storage() -> Any:
    if _is_origin_null_browser():
        _warn_storage_unavailable("window.origin is 'null'")
        return None
    try:
        import js  # type: ignore[import-not-found]

        return js.window.sessionStorage
    except Exception as err:
        _warn_storage_unavailable(str(err))
        return None


def _browser_window() -> Any:
    import js  # type: ignore[import-not-found]

    return js.window


def _create_event_proxy(handler: Callable[[Any], None]) -> Any:
    from pyodide import ffi  # type: ignore[import-not-found]

    return ffi.create_proxy(handler)


def _resolve_default(default: T | Callable[[], T]) -> T:
    if callable(default):
        return cast("Callable[[], T]", default)()
    return cast("T", default)


def _js_ffi_is_none(raw: Any) -> bool:
    from webcompy.ports._browser._raw import is_js_none

    return is_js_none(raw)


def _is_missing(raw: Any) -> bool:
    if raw is None:
        return True
    if IS_BROWSER_MAIN:
        return _js_ffi_is_none(raw)
    return False


def _is_missing_js(raw: Any) -> bool:
    if raw is None:
        return True
    return _js_ffi_is_none(raw)


def _read_raw_value(
    storage: Any,
    area: StorageArea,
    key: str,
    *,
    _on_unavailable: Callable[[], None] | None = None,
) -> str | None:
    if isinstance(storage, StoragePort):
        return storage.get_item(area, key)
    try:
        raw = storage.getItem(key)
    except Exception as err:
        if _is_storage_security_error(err):
            _warn_storage_unavailable(str(err))
            if _on_unavailable is not None:
                _on_unavailable()
        return None
    if _is_missing(raw):
        return None
    return str(raw)


def _decode_raw_value(key: str, raw: str | None, default: T | Callable[[], T]) -> T:
    if raw is None:
        return _resolve_default(default)
    try:
        return cast("T", json.loads(raw))
    except (ValueError, TypeError):
        logging.warning(f"webcompy storage: ignoring corrupted value for key {key!r}")
        return _resolve_default(default)


def _read(storage: Any, key: str, default: T | Callable[[], T], *, area: StorageArea = "local") -> T:
    return _decode_raw_value(key, _read_raw_value(storage, area, key), default)


def _write(
    storage: Any,
    key: str,
    value: Any,
    *,
    area: StorageArea = "local",
    _on_unavailable: Callable[[], None] | None = None,
) -> None:
    try:
        payload = json.dumps(value)
    except (TypeError, ValueError):
        logging.warning(f"webcompy storage: value for key {key!r} is not JSON-serializable; write skipped")
        return
    if isinstance(storage, StoragePort):
        storage.set_item(area, key, payload)
        return
    try:
        storage.setItem(key, payload)
    except Exception as err:
        if _is_storage_security_error(err):
            _warn_storage_unavailable(str(err))
            if _on_unavailable is not None:
                _on_unavailable()
            return
        logging.warning(f"webcompy storage: failed to write key {key!r}")


class _StorageSyncRegistry:
    """Per-app shared ``storage`` event listener with key-based dispatch."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[Callable[[str | None], None]]] = {}
        self._proxy: Any = None
        self._attached: bool = False

    def subscribe(self, key: str, callback: Callable[[str | None], None]) -> None:
        self._subscribers.setdefault(key, []).append(callback)
        self._ensure_attached()

    def unsubscribe(self, key: str, callback: Callable[[str | None], None]) -> None:
        callbacks = self._subscribers.get(key)
        if not callbacks:
            return
        with contextlib.suppress(ValueError):
            callbacks.remove(callback)
        if not callbacks:
            del self._subscribers[key]

    def _ensure_attached(self) -> None:
        if self._attached or _is_origin_null_browser():
            return
        try:
            window = _browser_window()
            self._proxy = _create_event_proxy(self._dispatch)
            window.addEventListener("storage", self._proxy)
            self._attached = True
        except Exception as err:
            if self._proxy is not None:
                with contextlib.suppress(Exception):
                    self._proxy.destroy()
                self._proxy = None
            _warn_storage_unavailable(str(err))

    def _dispatch(self, event: Any) -> None:
        key = None if _is_missing_js(event.key) else str(event.key)
        new_value = None if _is_missing_js(event.newValue) else str(event.newValue)
        if key is None:
            callbacks = [cb for subs in list(self._subscribers.values()) for cb in list(subs)]
        else:
            callbacks = list(self._subscribers.get(key, ()))
        for callback in callbacks:
            try:
                callback(new_value)
            except Exception as err:
                logging.warning(
                    f"webcompy storage: storage event handler for key {key!r} failed; continuing dispatch: {err}"
                )

    def dispose(self) -> None:
        if not self._attached:
            return
        with contextlib.suppress(Exception):
            _browser_window().removeEventListener("storage", self._proxy)
        with contextlib.suppress(Exception):
            self._proxy.destroy()
        self._proxy = None
        self._attached = False
        self._subscribers.clear()

    def __del__(self) -> None:
        with contextlib.suppress(Exception):
            self.dispose()


def _get_or_create_registry() -> _StorageSyncRegistry | None:
    scope = _get_app_di_scope()
    if scope is None:
        return None
    existing = scope.inject(_STORAGE_SYNC_REGISTRY_KEY, default=None)
    if existing is None:
        existing = _StorageSyncRegistry()
        scope.provide(_STORAGE_SYNC_REGISTRY_KEY, existing)
    return cast("_StorageSyncRegistry", existing)


def _register_destroy_unregister(
    key: str,
    callback: Callable[[str | None], None],
    registry: _StorageSyncRegistry,
) -> None:
    from webcompy.components._hooks import _register_before_destroy_chained

    def _unregister() -> None:
        registry.unsubscribe(key, callback)

    _register_before_destroy_chained(_unregister)


def _resolve_storage_port() -> StoragePort | None:
    scope = _active_di_scope.get(None) or _get_app_di_scope()
    if scope is None:
        return None
    return cast("StoragePort | None", scope.inject(STORAGE_PORT_KEY, default=None))


def _make(
    key: str,
    default: T | Callable[[], T],
    storage: Any | None,
    *,
    area: StorageArea = "local",
    sync_tabs: bool = False,
) -> Signal[T]:
    if storage is None:
        return Signal(_resolve_default(default))
    if isinstance(storage, StoragePort) and (storage.noop or storage.storage_unavailable):
        return Signal(_resolve_default(default))
    storage_unavailable = False

    def _mark_unavailable() -> None:
        nonlocal storage_unavailable
        storage_unavailable = True

    raw_initial = _read_raw_value(storage, area, key, _on_unavailable=_mark_unavailable)
    if storage_unavailable or (isinstance(storage, StoragePort) and storage.storage_unavailable):
        return Signal(_resolve_default(default))
    sig: Signal[T] = Signal(_decode_raw_value(key, raw_initial, default))
    applying_remote = False

    def _write_back(value: Any) -> None:
        if applying_remote or storage_unavailable or (isinstance(storage, StoragePort) and storage.storage_unavailable):
            return
        _write(storage, key, value, area=area, _on_unavailable=_mark_unavailable)

    sig.on_after_updating(_write_back)

    if not sync_tabs:
        return sig

    def _apply_remote(raw: str | None) -> None:
        nonlocal applying_remote
        if raw is None:
            new_value = _resolve_default(default)
        else:
            try:
                new_value = cast("T", json.loads(raw))
            except (ValueError, TypeError):
                logging.warning(f"webcompy storage: ignoring corrupted remote value for key {key!r}")
                new_value = _resolve_default(default)
        if sig.value == new_value:
            return
        applying_remote = True
        try:
            sig.value = new_value
        finally:
            applying_remote = False

    if isinstance(storage, StoragePort):
        from webcompy.components._hooks import _register_before_destroy_chained

        unsubscribe = storage.subscribe_storage(key, _apply_remote)
        _register_before_destroy_chained(unsubscribe)
        return sig

    registry = _get_or_create_registry()
    if registry is None:
        logging.warning(
            f"webcompy storage: sync_tabs=True for key {key!r} but no app DI scope is active; subscription skipped"
        )
        return sig

    registry.subscribe(key, _apply_remote)
    _register_destroy_unregister(key, _apply_remote, registry)
    return sig


@overload
def use_local_storage(key: str, default: Callable[[], T], *, sync_tabs: bool = False) -> Signal[T]: ...
@overload
def use_local_storage(key: str, default: T, *, sync_tabs: bool = False) -> Signal[T]: ...
def use_local_storage(
    key: str,
    default: T | Callable[[], T],
    *,
    sync_tabs: bool = False,
) -> Signal[T]:
    """Create a ``Signal`` persisted to ``localStorage``.

    Resolves the active :class:`~webcompy.ports.StoragePort` via DI when running
    inside a ``RenderContext`` or test harness, falling back to direct browser
    ``localStorage`` when invoked outside a context in main-thread Pyodide.
    In server/no-op contexts (``StoragePort.noop``) or non-browser environments
    without an active port, no storage API is accessed and ``Signal(default)``
    is returned.

    When ``sync_tabs=True`` and an active writable ``StoragePort`` (or browser
    app scope) is present, the signal additionally reacts to ``storage`` events
    fired by other tabs of the same origin: a write of ``key`` updates the signal
    to the incoming JSON-decoded value, and a removal (``removeItem`` or
    ``clear()``) resets it to ``default``. Concurrent writes follow
    last-writer-wins; applying a remote value never re-broadcasts.

    The value type is inferred from ``default``. To declare a wider
    type (for example an optional value), annotate the variable::

        theme: Signal[str | None] = use_local_storage("theme", None)

    Args:
        key: Storage key read at creation time and written back on every
            subsequent signal update.
        default: Initial value used when ``key`` is absent, or a
            zero-argument factory producing it.
        sync_tabs: When ``True``, the signal also reacts to cross-tab
            ``storage`` events fired for ``key``.

    Returns:
        A ``Signal[T]`` backed by ``localStorage`` when available; otherwise a
        plain signal seeded with ``default``.

    """
    if callable(default):
        _validate_factory(default)
    port = _resolve_storage_port()
    if port is not None:
        return _make(key, default, port, area="local", sync_tabs=sync_tabs)
    fallback_storage: Any | None = None
    if IS_BROWSER_MAIN:
        fallback_storage = _local_storage()
    elif is_live_client():
        logging.warning(f"webcompy storage: sync_tabs={sync_tabs} for key {key!r} without StoragePort in active scope")
    return _make(
        key,
        default,
        fallback_storage,
        area="local",
        sync_tabs=sync_tabs,
    )


@overload
def use_session_storage(key: str, default: Callable[[], T]) -> Signal[T]: ...
@overload
def use_session_storage(key: str, default: T) -> Signal[T]: ...
def use_session_storage(key: str, default: T | Callable[[], T]) -> Signal[T]:
    """Create a ``Signal`` persisted to ``sessionStorage``.

    Same semantics as :func:`use_local_storage` but backed by
    ``sessionStorage`` (per-tab lifetime).

    Args:
        key: Storage key read at creation time and written back on every
            subsequent signal update.
        default: Initial value used when ``key`` is absent, or a
            zero-argument factory producing it.

    Returns:
        A ``Signal[T]`` backed by ``sessionStorage`` when available; otherwise a
        plain signal seeded with ``default``.

    """
    if callable(default):
        _validate_factory(default)
    port = _resolve_storage_port()
    if port is not None:
        return _make(key, default, port, area="session")
    return _make(key, default, _session_storage() if IS_BROWSER_MAIN else None, area="session")


if TYPE_CHECKING:
    _check_value: Signal[str] = use_local_storage("k", "x")
    _check_factory: Signal[int] = use_local_storage("k", lambda: 0)
    _check_optional: Signal[str | None] = use_local_storage("k", None)
    _check_session_optional: Signal[dict[str, int] | None] = use_session_storage("k", None)
    _check_sync: Signal[str] = use_local_storage("k", "x", sync_tabs=True)
    _check_sync_factory: Signal[int] = use_local_storage("k", lambda: 0, sync_tabs=True)
