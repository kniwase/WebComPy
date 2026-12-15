"""Client-side file download port abstraction."""

from __future__ import annotations

from abc import ABC, abstractmethod


class DownloadPort(ABC):
    """Port abstracting browser-safe client-side file downloads.

    Implementations trigger a user download for binary or text payloads while
    managing Object URL cleanup safely across browsers. Server implementations
    set ``noop = True`` and perform no I/O.

    Attributes:
        noop: ``True`` on server/no-op ports so callers degrade cleanly during
            SSR and SSG.

    """

    noop: bool = False

    @abstractmethod
    def trigger_download(
        self,
        data: bytes | bytearray | memoryview | str,
        filename: str,
        mime_type: str = "application/octet-stream",
    ) -> None:
        """Trigger a client-side file download.

        Args:
            data: Binary buffer or text payload (encoded as UTF-8 when ``str``).
            filename: Suggested filename presented to the user.
            mime_type: MIME media type assigned to the downloaded file.

        """
        ...
