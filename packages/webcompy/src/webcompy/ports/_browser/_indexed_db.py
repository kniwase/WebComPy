"""Browser IndexedDB port backed by ``globalThis.indexedDB``."""

from __future__ import annotations

import asyncio
import contextlib
import sys
from collections.abc import Callable
from importlib import import_module
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._indexed_db import BufferLike, IndexedDBPort, StorageQuotaError
from webcompy.utils._environment import IS_EMSCRIPTEN, IS_WORKER, is_live_client


def _resolve_indexed_db_runtime() -> tuple[Any, Any, Any, Callable[[Any], bool]]:
    js_mod = import_module("js")
    pyodide_ffi = import_module("pyodide.ffi")
    is_none_fn: Any = None
    pyscript_mod = sys.modules.get("pyscript")
    if pyscript_mod is not None:
        ps_ffi = getattr(pyscript_mod, "ffi", None)
        is_none_fn = getattr(ps_ffi, "is_none", None)
    jsnull_val = getattr(pyodide_ffi, "jsnull", None)
    undef_val = getattr(js_mod, "undefined", None)

    def _is_none(obj: Any) -> bool:
        if obj is None:
            return True
        if callable(is_none_fn):
            return bool(is_none_fn(obj))
        if jsnull_val is not None and obj is jsnull_val:
            return True
        return undef_val is not None and obj is undef_val

    return js_mod, pyodide_ffi.create_proxy, pyodide_ffi.to_js, _is_none


def _extract_dom_error(target: Any, is_none: Callable[[Any], bool]) -> tuple[str, str]:
    err = getattr(target, "error", None)
    if is_none(err):
        return "", "IndexedDB operation failed"
    raw_name = getattr(err, "name", None)
    raw_msg = getattr(err, "message", None)
    name = "" if is_none(raw_name) else str(raw_name)
    message = str(raw_msg) if not is_none(raw_msg) else (name or "IndexedDB operation failed")
    return name, message


def _to_storage_exception(target: Any, is_none: Callable[[Any], bool], fallback_msg: str) -> WebComPyException:
    name, message = _extract_dom_error(target, is_none)
    if name == "QuotaExceededError":
        return StorageQuotaError(message or "IndexedDB quota exceeded")
    return WebComPyException(f"{fallback_msg}: {name}: {message}" if name else f"{fallback_msg}: {message}")


class BrowserIndexedDBPort(IndexedDBPort):
    """Browser ``IndexedDBPort`` usable on main thread, App Workers, and Compute Workers.

    Lazily opens a single-object-store database (``store_name="kv"`` by
    default) at schema version ``1`` and stores raw binary payloads as
    ``Uint8Array`` values without Base64 expansion.

    Args:
        db_name: IndexedDB database name.
        store_name: ObjectStore name within ``db_name``.

    Raises:
        WebComPyException: If constructed outside an Emscripten live-client or
            Web Worker runtime.

    """

    def __init__(self, db_name: str = "webcompy-storage", store_name: str = "kv") -> None:
        if not (IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)):
            raise WebComPyException("BrowserIndexedDBPort is only available in browser or worker environment")
        self._db_name = db_name
        self._store_name = store_name
        self._js, self._create_proxy, self._to_js, self._is_none = _resolve_indexed_db_runtime()
        self._db: Any = None
        self._open_future: asyncio.Future[Any] | None = None
        self._versionchange_proxy: Any = None

    def _destroy_proxy(self, proxy: Any) -> None:
        if proxy is not None and hasattr(proxy, "destroy"):
            with contextlib.suppress(Exception):
                proxy.destroy()

    def _release_db(self) -> None:
        db = self._db
        self._db = None
        self._open_future = None
        if db is not None:
            with contextlib.suppress(Exception):
                db.onversionchange = None
            with contextlib.suppress(Exception):
                db.close()
        self._destroy_proxy(self._versionchange_proxy)
        self._versionchange_proxy = None

    async def _get_db(self) -> Any:
        if self._db is not None:
            return self._db
        if self._open_future is not None:
            return await self._open_future

        idb_factory = getattr(self._js, "indexedDB", None)
        if self._is_none(idb_factory):
            raise WebComPyException("IndexedDB is unavailable in this browser context")
        assert idb_factory is not None

        loop = asyncio.get_running_loop()
        fut: asyncio.Future[Any] = loop.create_future()
        self._open_future = fut

        try:
            req = idb_factory.open(self._db_name, 1)
        except Exception as exc:
            self._open_future = None
            raise WebComPyException(f"Failed to open IndexedDB {self._db_name!r}: {exc}") from exc

        proxies: list[Any] = []

        def _cleanup_open_proxies() -> None:
            with contextlib.suppress(Exception):
                req.onupgradeneeded = None
                req.onsuccess = None
                req.onerror = None
                req.onblocked = None
            for proxy in proxies:
                self._destroy_proxy(proxy)
            proxies.clear()

        def _on_upgradeneeded(ev: Any) -> None:
            try:
                target = getattr(ev, "target", req)
                db = target.result
                if not bool(db.objectStoreNames.contains(self._store_name)):
                    db.createObjectStore(self._store_name)
            except Exception as exc:
                if not fut.done():
                    fut.set_exception(WebComPyException(f"Failed to upgrade IndexedDB {self._db_name!r}: {exc}"))

        def _on_versionchange(_ev: Any) -> None:
            self._release_db()

        def _on_success(ev: Any) -> None:
            try:
                target = getattr(ev, "target", req)
                db = target.result
                if self._open_future is not fut:
                    with contextlib.suppress(Exception):
                        db.close()
                    if not fut.done():
                        fut.set_exception(WebComPyException(f"IndexedDB port closed while opening {self._db_name!r}"))
                    return
                vc_proxy = self._create_proxy(_on_versionchange)
                self._versionchange_proxy = vc_proxy
                db.onversionchange = vc_proxy
                self._db = db
                if not fut.done():
                    fut.set_result(db)
            except Exception as exc:
                if not fut.done():
                    fut.set_exception(WebComPyException(f"Failed to initialize IndexedDB {self._db_name!r}: {exc}"))
            finally:
                _cleanup_open_proxies()

        def _on_error(ev: Any) -> None:
            target = getattr(ev, "target", req)
            if not fut.done():
                fut.set_exception(
                    _to_storage_exception(target, self._is_none, f"IndexedDB open failed for {self._db_name!r}")
                )
            self._open_future = None
            _cleanup_open_proxies()

        def _on_blocked(_ev: Any) -> None:
            if not fut.done():
                fut.set_exception(WebComPyException(f"IndexedDB open blocked for {self._db_name!r}"))
            self._open_future = None
            _cleanup_open_proxies()

        p_upgrade = self._create_proxy(_on_upgradeneeded)
        p_success = self._create_proxy(_on_success)
        p_error = self._create_proxy(_on_error)
        p_blocked = self._create_proxy(_on_blocked)
        proxies.extend([p_upgrade, p_success, p_error, p_blocked])
        req.onupgradeneeded = p_upgrade
        req.onsuccess = p_success
        req.onerror = p_error
        req.onblocked = p_blocked

        try:
            return await fut
        finally:
            if self._open_future is fut and self._db is None:
                self._open_future = None

    async def _run_tx(
        self,
        mode: str,
        op_name: str,
        fn: Callable[[Any], Any],
    ) -> Any:
        db = await self._get_db()
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[Any] = loop.create_future()
        tx = db.transaction(self._store_name, mode)
        store = tx.objectStore(self._store_name)
        proxies: list[Any] = []
        result_box: list[Any] = [None]

        def _cleanup() -> None:
            with contextlib.suppress(Exception):
                tx.oncomplete = None
                tx.onerror = None
                tx.onabort = None
            for proxy in proxies:
                self._destroy_proxy(proxy)
            proxies.clear()

        def _on_tx_complete(_ev: Any) -> None:
            if not fut.done():
                fut.set_result(result_box[0])
            _cleanup()

        def _on_tx_fail(ev: Any) -> None:
            target = getattr(ev, "target", tx)
            if not fut.done():
                fut.set_exception(_to_storage_exception(target, self._is_none, f"IndexedDB {op_name} failed"))
            _cleanup()

        p_complete = self._create_proxy(_on_tx_complete)
        p_error = self._create_proxy(_on_tx_fail)
        p_abort = self._create_proxy(_on_tx_fail)
        proxies.extend([p_complete, p_error, p_abort])
        tx.oncomplete = p_complete
        tx.onerror = p_error
        tx.onabort = p_abort

        req = fn(store)
        if req is not None:

            def _on_req_success(_ev: Any) -> None:
                result_box[0] = req.result

            def _on_req_error(ev: Any) -> None:
                target = getattr(ev, "target", req)
                if not fut.done():
                    fut.set_exception(_to_storage_exception(target, self._is_none, f"IndexedDB {op_name} failed"))

            p_req_ok = self._create_proxy(_on_req_success)
            p_req_err = self._create_proxy(_on_req_error)
            proxies.extend([p_req_ok, p_req_err])
            req.onsuccess = p_req_ok
            req.onerror = p_req_err

        return await fut

    async def get(self, key: str) -> bytes | None:
        """Read raw binary bytes stored under ``key``.

        Args:
            key: Storage key name.

        Returns:
            Stored ``bytes``, or ``None`` if absent.

        """
        raw = await self._run_tx("readonly", "get", lambda store: store.get(key))
        if self._is_none(raw):
            return None
        return bytes(self._js.Uint8Array.new(raw).to_bytes())

    async def put(self, key: str, value: BufferLike) -> None:
        """Store a binary buffer under ``key`` as a ``Uint8Array``.

        Browser ``QuotaExceededError`` failures from the underlying request or
        transaction abort are normalized into :class:`StorageQuotaError`.

        Args:
            key: Storage key name.
            value: Binary payload (``bytes``, ``bytearray``, or ``memoryview``).

        """
        raw_bytes = bytes(value)
        u8 = self._to_js(raw_bytes)
        await self._run_tx("readwrite", "put", lambda store: store.put(u8, key))

    async def delete(self, key: str) -> None:
        """Delete ``key`` from the ObjectStore if present.

        Args:
            key: Storage key name.

        """
        await self._run_tx("readwrite", "delete", lambda store: store.delete(key))

    async def keys(self, prefix: str = "") -> list[str]:
        """List stored keys matching ``prefix``.

        Args:
            prefix: Optional exact prefix filter.

        Returns:
            Matching key strings.

        """

        def _op(store: Any) -> Any:
            if not prefix:
                return store.getAllKeys()
            key_range = self._js.IDBKeyRange.bound(prefix, prefix + "\uffff", False, False)
            return store.getAllKeys(key_range)

        raw_keys = await self._run_tx("readonly", "keys", _op)
        if self._is_none(raw_keys):
            return []
        result = [str(k) for k in raw_keys]
        if prefix:
            return [k for k in result if k.startswith(prefix)]
        return result

    async def clear(self, prefix: str = "") -> None:
        """Delete all keys matching ``prefix``.

        Args:
            prefix: Optional exact prefix filter. Empty string clears all keys.

        """
        if not prefix:
            await self._run_tx("readwrite", "clear", lambda store: store.clear())
            return

        db = await self._get_db()
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[None] = loop.create_future()
        tx = db.transaction(self._store_name, "readwrite")
        store = tx.objectStore(self._store_name)
        key_range = self._js.IDBKeyRange.bound(prefix, prefix + "\uffff", False, False)
        req = store.getAllKeys(key_range)
        proxies: list[Any] = []

        def _cleanup() -> None:
            with contextlib.suppress(Exception):
                tx.oncomplete = None
                tx.onerror = None
                tx.onabort = None
                req.onsuccess = None
                req.onerror = None
            for proxy in proxies:
                self._destroy_proxy(proxy)
            proxies.clear()

        def _on_keys(_ev: Any) -> None:
            raw_keys = req.result
            if not self._is_none(raw_keys):
                for raw_key in raw_keys:
                    key_str = str(raw_key)
                    if key_str.startswith(prefix):
                        store.delete(raw_key)

        def _on_complete(_ev: Any) -> None:
            if not fut.done():
                fut.set_result(None)
            _cleanup()

        def _on_fail(ev: Any) -> None:
            target = getattr(ev, "target", tx)
            if not fut.done():
                fut.set_exception(_to_storage_exception(target, self._is_none, "IndexedDB clear failed"))
            _cleanup()

        p_keys = self._create_proxy(_on_keys)
        p_req_err = self._create_proxy(_on_fail)
        p_complete = self._create_proxy(_on_complete)
        p_error = self._create_proxy(_on_fail)
        p_abort = self._create_proxy(_on_fail)
        proxies.extend([p_keys, p_req_err, p_complete, p_error, p_abort])
        req.onsuccess = p_keys
        req.onerror = p_req_err
        tx.oncomplete = p_complete
        tx.onerror = p_error
        tx.onabort = p_abort
        await fut

    def close(self) -> None:
        """Close any open ``IDBDatabase`` handle and destroy FFI proxies."""
        self._release_db()
