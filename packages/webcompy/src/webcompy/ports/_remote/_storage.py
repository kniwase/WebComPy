"""Worker-side remote storage port backed by snapshot mirrors and UI IR ops."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING

from webcompy import logging
from webcompy.ports._remote._protocol import (
    make_storage_listen_message,
    op_storage_remove,
    op_storage_set,
)
from webcompy.ports._storage import StorageArea, StoragePort

if TYPE_CHECKING:
    from webcompy.ports._remote._dom import RemoteDOMPort
    from webcompy.ports._remote._transport import RemoteTransport


class RemoteStoragePort(StoragePort):
    """Remote ``StoragePort`` synchronizing worker state with host Web Storage.

    Reads are served synchronously from snapshot-seeded in-memory dictionaries
    for ``"local"`` and ``"session"`` areas. Writes update the local mirror and
    emit ``st_set`` / ``st_rm`` patch instructions over the paired
    :class:`RemoteDOMPort`. Cross-tab updates received via ``storage_ev``
    control messages update the mirror and dispatch local-storage listeners.

    Args:
        dom_port: Worker shadow DOM port used to emit storage mutations.
        transport: Peer transport used to toggle ``storage_listen``.
        initial_local: Initial ``localStorage`` snapshot mapping.
        initial_session: Initial ``sessionStorage`` snapshot mapping.
        storage_unavailable: Boolean or area mapping indicating that browser
            storage access was blocked (e.g. ``SecurityError``).

    """

    def __init__(
        self,
        dom_port: RemoteDOMPort,
        transport: RemoteTransport,
        *,
        initial_local: Mapping[str, str] | None = None,
        initial_session: Mapping[str, str] | None = None,
        storage_unavailable: bool | Mapping[str, bool] | None = None,
    ) -> None:
        self._dom_port = dom_port
        self._transport = transport
        self._areas: dict[StorageArea, dict[str, str]] = {
            "local": {str(k): str(v) for k, v in (initial_local or {}).items()},
            "session": {str(k): str(v) for k, v in (initial_session or {}).items()},
        }
        if isinstance(storage_unavailable, bool):
            self._unavailable: dict[StorageArea, bool] = {
                "local": storage_unavailable,
                "session": storage_unavailable,
            }
        else:
            unavailable = storage_unavailable or {}
            self._unavailable = {
                "local": bool(unavailable.get("local", False)),
                "session": bool(unavailable.get("session", False)),
            }
        self._subscribers: dict[str, list[Callable[[str | None], None]]] = {}
        self._listening: bool = False

    def _area_store(self, area: StorageArea) -> dict[str, str]:
        return self._areas[area]

    def _total_subscribers(self) -> int:
        return sum(len(callbacks) for callbacks in self._subscribers.values())

    def get_item(self, area: StorageArea, key: str) -> str | None:
        """Read a stored string value from the shadow storage mirror.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.

        Returns:
            Stored string, or ``None`` when absent or when the host reported
            storage access as unavailable.

        """
        if self._unavailable[area]:
            return None
        return self._area_store(area).get(key)

    def set_item(self, area: StorageArea, key: str, value: str) -> None:
        """Update the shadow mirror and emit a host ``st_set`` instruction.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.
            value: String payload to write.

        """
        if self._unavailable[area]:
            logging.warning(f"webcompy storage: failed to write key {key!r} ({area} storage unavailable)")
            return
        self._area_store(area)[key] = value
        self._dom_port.emit(op_storage_set(area, key, value))

    def remove_item(self, area: StorageArea, key: str) -> None:
        """Delete a key from the shadow mirror and emit a host ``st_rm`` instruction.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.

        """
        if self._unavailable[area]:
            logging.warning(f"webcompy storage: failed to remove key {key!r} ({area} storage unavailable)")
            return
        self._area_store(area).pop(key, None)
        self._dom_port.emit(op_storage_remove(area, key))

    def subscribe_storage(
        self,
        key: str,
        callback: Callable[[str | None], None],
    ) -> Callable[[], None]:
        """Subscribe to cross-tab host ``"storage"`` events for ``key``.

        Args:
            key: Local storage key name to watch.
            callback: Handler receiving the raw ``newValue`` or ``None``.

        Returns:
            Idempotent unsubscribe callable disabling host listening when the
            final subscriber is removed.

        """
        self._subscribers.setdefault(key, []).append(callback)
        if not self._listening:
            self._listening = True
            self._transport.send_control(make_storage_listen_message(True))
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
            if self._listening and self._total_subscribers() == 0:
                self._listening = False
                self._transport.send_control(make_storage_listen_message(False))

        return _unsubscribe

    def apply_storage_event(
        self,
        key: str | None,
        new_value: str | None,
        *,
        area: StorageArea = "local",
    ) -> None:
        """Apply an inbound ``storage_ev`` notification and notify local subscribers.

        Args:
            key: Changed key name, or ``None`` when ``Storage.clear()`` fired.
            new_value: Updated string value, or ``None`` on removal/clear.
            area: Storage area reported by the browser (defaults to ``"local"``).

        """
        store = self._area_store(area)
        if key is None:
            store.clear()
        elif new_value is None:
            store.pop(key, None)
        else:
            store[key] = new_value

        if area != "local":
            return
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
        """Clear all registered subscribers and disable host storage forwarding."""
        self._subscribers.clear()
        if self._listening:
            self._listening = False
            with contextlib.suppress(Exception):
                self._transport.send_control(make_storage_listen_message(False))
