"""Blob Object URL port abstraction for revocable ``blob:`` URLs."""

from __future__ import annotations

from abc import ABC, abstractmethod


class BlobUrlPort(ABC):
    """Port abstracting browser ``URL.createObjectURL`` and ``URL.revokeObjectURL``.

    Implementations mint revocable ``blob:`` Object URLs from in-memory binary
    buffers and release their underlying browser storage on demand. Server
    implementations set ``noop = True`` and perform no I/O.

    Attributes:
        noop: ``True`` on server/no-op ports so callers degrade cleanly during
            SSR and SSG without minting URLs.

    """

    noop: bool = False

    @abstractmethod
    def create_object_url(
        self,
        data: bytes | bytearray | memoryview,
        mime_type: str = "application/octet-stream",
    ) -> str:
        """Create a ``blob:`` Object URL backed by ``data``.

        Empty buffers (``b""``) produce a valid zero-byte ``Blob`` URL.

        Args:
            data: Raw binary payload to expose through the Object URL.
            mime_type: MIME media type assigned to the underlying ``Blob``.

        Returns:
            Newly minted ``blob:`` Object URL string (or ``""`` on no-op ports).

        """
        ...

    @abstractmethod
    def revoke_object_url(self, url: str) -> None:
        """Release a previously created ``blob:`` Object URL.

        Args:
            url: Object URL string previously returned by :meth:`create_object_url`.

        """
        ...
