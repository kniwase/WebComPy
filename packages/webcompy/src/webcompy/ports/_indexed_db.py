"""IndexedDB binary key-value storage port abstraction."""

from __future__ import annotations

from abc import ABC, abstractmethod

from webcompy.exception import WebComPyException

BufferLike = bytes | bytearray | memoryview
"""Binary buffer types accepted by :meth:`IndexedDBPort.put`."""


class StorageQuotaError(WebComPyException):
    """Raised when an IndexedDB write exceeds the origin or configured quota."""


class IndexedDBPort(ABC):
    """Port abstracting asynchronous binary key-value persistence via IndexedDB.

    Implementations operate across browser main-thread, App Worker, Compute
    Worker, server (no-op), and test environments using raw binary buffers.
    Server implementations set ``noop = True`` so callers skip I/O cleanly.

    Attributes:
        noop: ``True`` on server/no-op ports so callers skip IndexedDB I/O.

    """

    noop: bool = False

    @abstractmethod
    async def get(self, key: str) -> bytes | None:
        """Read the raw binary payload stored under ``key``.

        Args:
            key: Storage key name.

        Returns:
            Stored ``bytes`` payload, or ``None`` when ``key`` is absent or
            unavailable.

        """
        ...

    @abstractmethod
    async def put(self, key: str, value: BufferLike) -> None:
        """Persist a binary payload under ``key``.

        Args:
            key: Storage key name.
            value: Binary payload (``bytes``, ``bytearray``, or ``memoryview``).

        Raises:
            StorageQuotaError: When the write exceeds storage quota.

        """
        ...

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Remove ``key`` from the store if present.

        Args:
            key: Storage key name.

        """
        ...

    @abstractmethod
    async def keys(self, prefix: str = "") -> list[str]:
        """List stored keys matching ``prefix``.

        Args:
            prefix: Optional key prefix filter. Empty string returns all keys.

        Returns:
            List of matching key strings.

        """
        ...

    @abstractmethod
    async def clear(self, prefix: str = "") -> None:
        """Remove all keys matching ``prefix``.

        Args:
            prefix: Optional key prefix filter. Empty string clears all keys.

        """
        ...

    def close(self) -> None:  # noqa: B027
        """Release any open database handle and FFI proxies held by this port."""
