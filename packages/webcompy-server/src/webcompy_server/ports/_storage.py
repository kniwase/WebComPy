"""Server-side no-op storage port."""

from __future__ import annotations

from collections.abc import Callable

from webcompy.ports._storage import StorageArea, StoragePort


def _noop_unsubscribe() -> None:
    pass


class ServerStoragePort(StoragePort):
    """Server-side ``StoragePort`` performing no storage I/O."""

    noop: bool = True

    def get_item(self, area: StorageArea, key: str) -> str | None:
        """Return ``None`` on the server without accessing browser storage.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.

        Returns:
            Always ``None`` on the server.

        """
        return None

    def set_item(self, area: StorageArea, key: str, value: str) -> None:
        """No-op storage write on the server.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.
            value: String payload (ignored).

        """

    def remove_item(self, area: StorageArea, key: str) -> None:
        """No-op storage removal on the server.

        Args:
            area: Target storage area (``"local"`` or ``"session"``).
            key: Storage key name.

        """

    def subscribe_storage(
        self,
        key: str,
        callback: Callable[[str | None], None],
    ) -> Callable[[], None]:
        """Return a no-op unsubscribe callable without registering listeners.

        Args:
            key: Local storage key name (ignored).
            callback: Handler callback (ignored).

        Returns:
            A no-op callable.

        """
        return _noop_unsubscribe
