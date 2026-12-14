"""Worker-side remote download port delegating to ``RemoteHostPort.trigger_download``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from webcompy.ports._download import DownloadPort

if TYPE_CHECKING:
    from webcompy.ports._remote._host import RemoteHostPort


class RemoteDownloadPort(DownloadPort):
    """Worker-side ``DownloadPort`` forwarding downloads across ``RemoteHostPort``.

    Args:
        host_port: Owning :class:`RemoteHostPort` connected to the main thread.

    """

    def __init__(self, host_port: RemoteHostPort) -> None:
        self._host_port = host_port

    def trigger_download(
        self,
        data: bytes | bytearray | memoryview | str,
        filename: str,
        mime_type: str = "application/octet-stream",
    ) -> None:
        """Encode ``str`` payloads to UTF-8 and delegate download transfer to the host.

        Args:
            data: Binary buffer or text payload (encoded as UTF-8 when ``str``).
            filename: Suggested download filename passed to the host renderer.
            mime_type: MIME media type assigned to the downloaded ``Blob``.

        """
        raw_bytes: bytes | memoryview
        if isinstance(data, str):
            raw_bytes = data.encode("utf-8")
        elif isinstance(data, bytearray):
            raw_bytes = bytes(data)
        else:
            raw_bytes = data
        self._host_port.trigger_download(raw_bytes, filename, mime_type)
