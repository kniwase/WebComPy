"""Browser storage port backed by ``localStorage`` and ``sessionStorage``."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from importlib import import_module
from typing import Any

from webcompy import logging
from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._browser._raw import is_js_none
from webcompy.ports._storage import StorageArea, StoragePort
from webcompy.utils._environment import IS_BROWSER_MAIN


class BrowserStoragePort(StoragePort):
    """Browser ``StoragePort`` wrapping ``window.localStorage`` and ``window.sessionStorage``."""

    def __init__(self) -> None:
        if not IS_BROWSER_MAIN:
            raise WebComPyException("BrowserStoragePort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser
        self._ffi = import_module("pyodide.ffi")
        self._subscribers: dict[str, list[Callable[[str | None], None]]] = {}
        self._proxy: Any = None
        self._attached: bool = False
        self.storage_unavailable: bool = False
        self._storage_unavailable_warned: bool = False
        if self._is_origin_null():
            self._mark_storage_unavailable("window.origin is 'null'")

    def _is_origin_null(self) -> bool:
        try:
            return str(getattr(self._browser.window, "origin", "")) == "null"
        except Exception:
            return False

    def _mark_storage_unavailable(self, reason: str) -> None:
        self.storage_unavailable = True
        if not self._storage_unavailable_warned:
            self._storage_unavailable_warned = True
            logging.warning(f"webcompy storage: storage_unavailable ({reason}); falling back to in-memory state")

    def _is_missing(self, raw: Any) -> bool:
        return is_js_none(raw)

    def _get_storage(self, area: StorageArea) -> Any:
        win = self._browser.window
        return win.localStorage if area == "local" else win.sessionStorage

    def get_item(self, area: StorageArea, key: str) -> str | None:
        """Read a stored string value from the specified Web Storage area.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.

        Returns:
            Stored string, or ``None`` when absent or blocked by storage policy.

        """
        if self.storage_unavailable:
            return None
        try:
            storage = self._get_storage(area)
        except Exception as err:
            self._mark_storage_unavailable(str(err))
            return None
        try:
            raw = storage.getItem(key)
        except Exception as err:
            if "SecurityError" in f"{type(err).__name__}: {err}" or self._is_origin_null():
                self._mark_storage_unavailable(str(err))
            return None
        if self._is_missing(raw):
            return None
        return str(raw)

    def set_item(self, area: StorageArea, key: str, value: str) -> None:
        """Persist a serialized string value in the specified Web Storage area.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.
            value: String payload to write.

        """
        if self.storage_unavailable:
            return
        try:
            storage = self._get_storage(area)
        except Exception as err:
            self._mark_storage_unavailable(str(err))
            return
        try:
            storage.setItem(key, value)
        except Exception as err:
            if "SecurityError" in f"{type(err).__name__}: {err}" or self._is_origin_null():
                self._mark_storage_unavailable(str(err))
                return
            logging.warning(f"webcompy storage: failed to write key {key!r}")

    def remove_item(self, area: StorageArea, key: str) -> None:
        """Remove a key from the specified Web Storage area.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.

        """
        if self.storage_unavailable:
            return
        try:
            storage = self._get_storage(area)
        except Exception as err:
            self._mark_storage_unavailable(str(err))
            return
        try:
            storage.removeItem(key)
        except Exception as err:
            if "SecurityError" in f"{type(err).__name__}: {err}" or self._is_origin_null():
                self._mark_storage_unavailable(str(err))
                return
            logging.warning(f"webcompy storage: failed to remove key {key!r}")

    def _ensure_attached(self) -> None:
        if self._attached or self.storage_unavailable:
            return
        try:
            self._proxy = self._ffi.create_proxy(self._dispatch)
            self._browser.window.addEventListener("storage", self._proxy)
            self._attached = True
        except Exception as err:
            if self._proxy is not None:
                with contextlib.suppress(Exception):
                    self._proxy.destroy()
                self._proxy = None
            self._mark_storage_unavailable(str(err))

    def _detach_if_empty(self) -> None:
        if self._subscribers or not self._attached:
            return
        with contextlib.suppress(Exception):
            self._browser.window.removeEventListener("storage", self._proxy)
        with contextlib.suppress(Exception):
            self._proxy.destroy()
        self._proxy = None
        self._attached = False

    def _dispatch(self, event: Any) -> None:
        storage_area = getattr(event, "storageArea", None)
        if not self._is_missing(storage_area):
            with contextlib.suppress(Exception):
                local = self._browser.window.localStorage
                if not self._is_missing(local) and storage_area != local:
                    return
        raw_key = getattr(event, "key", None)
        raw_val = getattr(event, "newValue", None)
        key = None if self._is_missing(raw_key) else str(raw_key)
        new_value = None if self._is_missing(raw_val) else str(raw_val)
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

    def subscribe_storage(
        self,
        key: str,
        callback: Callable[[str | None], None],
    ) -> Callable[[], None]:
        """Subscribe to cross-tab ``window`` ``"storage"`` events for ``key``.

        Args:
            key: Local storage key name to watch.
            callback: Handler receiving the raw ``newValue`` or ``None``.

        Returns:
            Idempotent unsubscribe callback releasing the shared listener when empty.

        """
        if self.storage_unavailable:
            return lambda: None
        self._subscribers.setdefault(key, []).append(callback)
        self._ensure_attached()
        active = True

        def _unsubscribe() -> None:
            nonlocal active
            if not active:
                return
            active = False
            callbacks = self._subscribers.get(key)
            if not callbacks:
                return
            with contextlib.suppress(ValueError):
                callbacks.remove(callback)
            if not callbacks:
                del self._subscribers[key]
            self._detach_if_empty()

        return _unsubscribe

    def dispose(self) -> None:
        """Remove the shared ``storage`` event listener and clear all subscribers."""
        self._subscribers.clear()
        if not self._attached:
            return
        with contextlib.suppress(Exception):
            self._browser.window.removeEventListener("storage", self._proxy)
        with contextlib.suppress(Exception):
            self._proxy.destroy()
        self._proxy = None
        self._attached = False
