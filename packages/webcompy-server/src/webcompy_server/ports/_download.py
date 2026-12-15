"""Server-side no-op ``DownloadPort`` for SSR and SSG."""

from __future__ import annotations

from webcompy.ports._download import DownloadPort


class ServerDownloadPort(DownloadPort):
    """Server-side ``DownloadPort`` that degrades to a marked no-op during SSR/SSG.

    Attributes:
        noop: Always ``True`` so callers skip downloads during SSR/SSG.

    """

    noop: bool = True

    def trigger_download(
        self,
        data: bytes | bytearray | memoryview | str,
        filename: str,
        mime_type: str = "application/octet-stream",
    ) -> None:
        """Perform no I/O during SSR/SSG.

        Args:
            data: Ignored payload.
            filename: Ignored filename.
            mime_type: Ignored MIME type.

        """
        return None
