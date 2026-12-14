"""Server-side no-op ``BlobUrlPort`` for SSR and SSG."""

from __future__ import annotations

from webcompy.ports._blob_url import BlobUrlPort


class ServerBlobUrlPort(BlobUrlPort):
    """Server-side ``BlobUrlPort`` that degrades to a marked no-op during SSR/SSG.

    Attributes:
        noop: Always ``True`` so callers skip Object URL creation during SSR/SSG.

    """

    noop: bool = True

    def create_object_url(
        self,
        data: bytes | bytearray | memoryview,
        mime_type: str = "application/octet-stream",
    ) -> str:
        """Return an empty string without creating a Blob URL.

        Args:
            data: Ignored binary payload.
            mime_type: Ignored MIME type.

        Returns:
            Always ``""``.

        """
        return ""

    def revoke_object_url(self, url: str) -> None:
        """Ignore Object URL revocation on the server.

        Args:
            url: Ignored Object URL string.

        """
        return None
