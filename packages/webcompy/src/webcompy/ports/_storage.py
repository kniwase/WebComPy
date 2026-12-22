"""Web Storage port abstraction for persistent local and session key-value state."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Literal

StorageArea = Literal["local", "session"]
"""Web Storage backend selector: ``"local"`` or ``"session"``."""


class StoragePort(ABC):
    """Port abstracting browser ``localStorage`` and ``sessionStorage`` access.

    Implementations provide synchronous read/write/removal for both areas
    plus cross-tab ``storage`` event subscriptions for local storage. Server
    implementations set ``noop = True`` and perform no storage I/O.

    Attributes:
        noop: ``True`` on server/no-op ports so callers skip storage reads,
            writes, and cross-tab subscriptions.
        storage_unavailable: ``True`` when browser Web Storage is inaccessible
            (for example under ``file://`` / ``null`` origin or blocked by
            storage policy) and storage operations degrade to in-memory
            no-ops.

    """

    noop: bool = False
    storage_unavailable: bool = False

    @abstractmethod
    def get_item(self, area: StorageArea, key: str) -> str | None:
        """Read a serialized item string from the specified storage area.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.

        Returns:
            Stored string value, or ``None`` when absent or unavailable.

        """
        ...

    @abstractmethod
    def set_item(self, area: StorageArea, key: str, value: str) -> None:
        """Write a serialized item string to the specified storage area.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.
            value: String payload to persist.

        """
        ...

    @abstractmethod
    def remove_item(self, area: StorageArea, key: str) -> None:
        """Remove an item from the specified storage area.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.

        """
        ...

    @abstractmethod
    def subscribe_storage(
        self,
        key: str,
        callback: Callable[[str | None], None],
    ) -> Callable[[], None]:
        """Subscribe to cross-tab updates affecting ``key`` in local storage.

        Callbacks receive the raw ``newValue`` string (or ``None`` when removed
        or cleared).

        Args:
            key: Local storage key to watch.
            callback: Handler invoked with ``newValue`` or ``None``.

        Returns:
            Idempotent unsubscribe callable.

        """
        ...

    def dispose(self) -> None:  # noqa: B027
        """Release any registered event listeners or resources held by this port."""
