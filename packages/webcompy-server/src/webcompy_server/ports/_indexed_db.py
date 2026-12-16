"""Server-side no-op IndexedDB port."""

from __future__ import annotations

from webcompy.ports._indexed_db import BufferLike, IndexedDBPort


class ServerIndexedDBPort(IndexedDBPort):
    """Server-side ``IndexedDBPort`` that degrades to a marked no-op during SSR/SSG."""

    noop: bool = True

    async def get(self, key: str) -> bytes | None:
        """Return ``None`` on the server without performing storage I/O.

        Args:
            key: Storage key name (ignored).

        Returns:
            Always ``None``.

        """
        return None

    async def put(self, key: str, value: BufferLike) -> None:
        """No-op binary write on the server.

        Args:
            key: Storage key name (ignored).
            value: Binary payload (ignored).

        """

    async def delete(self, key: str) -> None:
        """No-op delete on the server.

        Args:
            key: Storage key name (ignored).

        """

    async def keys(self, prefix: str = "") -> list[str]:
        """Return an empty key list on the server.

        Args:
            prefix: Key prefix filter (ignored).

        Returns:
            Always ``[]``.

        """
        return []

    async def clear(self, prefix: str = "") -> None:
        """No-op clear on the server.

        Args:
            prefix: Key prefix filter (ignored).

        """
