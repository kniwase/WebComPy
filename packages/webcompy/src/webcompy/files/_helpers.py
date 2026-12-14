"""Public helpers for file extraction, HTML ``accept`` matching, and client downloads."""

from __future__ import annotations

from typing import TYPE_CHECKING

from webcompy.di import inject
from webcompy.files._local_file import BufferLike, LocalFile
from webcompy.ports._keys import DOWNLOAD_PORT_KEY, FILE_PORT_KEY

if TYPE_CHECKING:
    from webcompy.ports._dom import DOMEvent


def extract_files(event: DOMEvent) -> list[LocalFile]:
    """Extract local files from a DOM ``change`` or ``drop`` event.

    Delegates to the active :class:`FilePort`. Returns ``[]`` during SSR/SSG
    or when no non-noop ``FilePort`` is provisioned.

    Args:
        event: DOM event received from an ``<input type="file">`` or drop target.

    Returns:
        List of wrapped :class:`LocalFile` instances.

    """
    file_port = inject(FILE_PORT_KEY, default=None)
    if file_port is None or file_port.noop:
        return []
    return file_port.extract_files(event)


def matches_accept(file: LocalFile, accept: str) -> bool:
    """Return whether ``file`` satisfies an HTML ``accept`` attribute specifier.

    Evaluates comma-separated file extensions (``.csv``), wildcard MIME types
    (``image/*``), and exact MIME types (``application/pdf``) case-insensitively,
    stripping MIME parameters such as ``;charset=utf-8``. Empty or whitespace-only
    ``accept`` strings match all files per the HTML specification.

    Args:
        file: Local file whose ``name`` and ``mime_type`` are checked.
        accept: HTML ``accept`` attribute string.

    Returns:
        ``True`` if ``file`` matches at least one token (or ``accept`` is blank),
        otherwise ``False``.

    """
    if not accept or not accept.strip():
        return True

    tokens = [part.strip().lower() for part in accept.split(",") if part.strip()]
    if not tokens:
        return True

    file_name = file.name.lower()
    file_mime = file.mime_type.split(";", 1)[0].strip().lower()

    for token in tokens:
        if token.startswith("."):
            if file_name.endswith(token):
                return True
            continue
        mime_token = token.split(";", 1)[0].strip()
        if mime_token == "*/*":
            return True
        if mime_token.endswith("/*"):
            prefix = mime_token[:-1]
            if file_mime and file_mime.startswith(prefix):
                return True
            continue
        if file_mime and file_mime == mime_token:
            return True

    return False


def download_bytes(
    data: BufferLike,
    filename: str,
    *,
    mime_type: str = "application/octet-stream",
) -> None:
    """Trigger a client-side download for binary data.

    Delegates to the active :class:`DownloadPort`. Acts as a safe no-op during
    SSR/SSG or when no non-noop ``DownloadPort`` is provisioned.

    Args:
        data: Binary payload (``bytes``, ``bytearray``, or ``memoryview``).
        filename: Suggested download filename.
        mime_type: MIME media type assigned to the downloaded file.

    """
    download_port = inject(DOWNLOAD_PORT_KEY, default=None)
    if download_port is None or download_port.noop:
        return
    download_port.trigger_download(data, filename, mime_type)


def download_text(
    text: str,
    filename: str,
    *,
    mime_type: str = "text/plain;charset=utf-8",
) -> None:
    """Trigger a client-side download for a text string.

    Delegates to the active :class:`DownloadPort` (which encodes the string as
    UTF-8). Acts as a safe no-op during SSR/SSG or when no non-noop
    ``DownloadPort`` is provisioned.

    Args:
        text: Text content to save.
        filename: Suggested download filename.
        mime_type: MIME media type assigned to the downloaded file.

    """
    download_port = inject(DOWNLOAD_PORT_KEY, default=None)
    if download_port is None or download_port.noop:
        return
    download_port.trigger_download(text, filename, mime_type)
