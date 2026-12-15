"""Platform-agnostic local file abstraction with async and chunked reading."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import TypeAlias

BufferLike: TypeAlias = bytes | bytearray | memoryview
"""Binary buffer accepted by file, blob, and download APIs."""


class LocalFile(ABC):
    """Abstract handle representing a user-selected or in-memory local file.

    Exposes synchronous metadata properties alongside asynchronous whole-file
    and chunked streaming readers so application code works identically across
    main-thread Pyodide, worker-hosted hybrid runtimes, and browserless unit
    tests.

    Attributes:
        name: Base filename reported by the host (for example ``"data.csv"``).
        size: File length in bytes.
        mime_type: MIME media type string (may be empty if unknown).
        last_modified: Last modification timestamp in epoch milliseconds.

    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the base filename."""
        ...

    @property
    @abstractmethod
    def size(self) -> int:
        """Return the file size in bytes."""
        ...

    @property
    @abstractmethod
    def mime_type(self) -> str:
        """Return the MIME type string (empty string if unspecified)."""
        ...

    @property
    @abstractmethod
    def last_modified(self) -> int:
        """Return the last modification time in epoch milliseconds."""
        ...

    @abstractmethod
    async def read_bytes(self) -> bytes:
        """Read and return the complete file contents as ``bytes``.

        Returns:
            Complete binary contents of the file.

        """
        ...

    async def read_text(self, encoding: str = "utf-8", errors: str = "strict") -> str:
        """Read and decode the complete file contents as text.

        Args:
            encoding: Character encoding used to decode the raw bytes.
            errors: Error handling scheme passed to ``bytes.decode``.

        Returns:
            Decoded string contents of the file.

        """
        data = await self.read_bytes()
        return data.decode(encoding, errors=errors)

    @abstractmethod
    def read_chunks(self, chunk_size: int = 1024 * 1024) -> AsyncIterator[bytes]:
        """Stream the file contents in bounded chunks of at most ``chunk_size`` bytes.

        Args:
            chunk_size: Maximum number of bytes yielded per chunk (must be ``> 0``).

        Returns:
            An asynchronous iterator yielding consecutive ``bytes`` chunks.

        Raises:
            ValueError: If ``chunk_size`` is less than or equal to ``0``.

        """
        ...

    @classmethod
    def from_bytes(
        cls,
        name: str,
        data: BufferLike,
        *,
        mime_type: str = "application/octet-stream",
        last_modified: int = 0,
    ) -> LocalFile:
        """Construct an in-memory ``LocalFile`` backed by binary data.

        Args:
            name: Filename exposed via :attr:`name`.
            data: Binary payload copied into immutable ``bytes``.
            mime_type: MIME type exposed via :attr:`mime_type`.
            last_modified: Last modification timestamp in epoch milliseconds.

        Returns:
            An in-memory :class:`LocalFile` instance.

        """
        return _InMemoryLocalFile(
            name=name,
            data=bytes(data),
            mime_type=mime_type,
            last_modified=last_modified,
        )

    @classmethod
    def from_text(
        cls,
        name: str,
        text: str,
        *,
        mime_type: str = "text/plain;charset=utf-8",
        encoding: str = "utf-8",
        last_modified: int = 0,
    ) -> LocalFile:
        """Construct an in-memory ``LocalFile`` encoded from a string.

        Args:
            name: Filename exposed via :attr:`name`.
            text: Text content to encode into bytes.
            mime_type: MIME type exposed via :attr:`mime_type`.
            encoding: Encoding used to convert ``text`` into bytes.
            last_modified: Last modification timestamp in epoch milliseconds.

        Returns:
            An in-memory :class:`LocalFile` instance.

        """
        return _InMemoryLocalFile(
            name=name,
            data=text.encode(encoding),
            mime_type=mime_type,
            last_modified=last_modified,
        )


class _InMemoryLocalFile(LocalFile):
    def __init__(
        self,
        *,
        name: str,
        data: bytes,
        mime_type: str,
        last_modified: int,
    ) -> None:
        self._name = name
        self._data = data
        self._mime_type = mime_type
        self._last_modified = int(last_modified)

    @property
    def name(self) -> str:
        return self._name

    @property
    def size(self) -> int:
        return len(self._data)

    @property
    def mime_type(self) -> str:
        return self._mime_type

    @property
    def last_modified(self) -> int:
        return self._last_modified

    async def read_bytes(self) -> bytes:
        return self._data

    def read_chunks(self, chunk_size: int = 1024 * 1024) -> AsyncIterator[bytes]:
        if chunk_size <= 0:
            raise ValueError(f"chunk_size must be positive, got {chunk_size}")

        async def _iter() -> AsyncIterator[bytes]:
            total = len(self._data)
            for offset in range(0, total, chunk_size):
                yield self._data[offset : offset + chunk_size]

        return _iter()
