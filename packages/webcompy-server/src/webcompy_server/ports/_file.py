"""Server-side no-op ``FilePort`` for SSR and SSG."""

from __future__ import annotations

from typing import TYPE_CHECKING

from webcompy.ports._file import FilePort

if TYPE_CHECKING:
    from webcompy.files._local_file import LocalFile
    from webcompy.ports._dom import DOMEvent


class ServerFilePort(FilePort):
    """Server-side ``FilePort`` that degrades to a marked no-op during SSR/SSG.

    Attributes:
        noop: Always ``True`` so callers skip file extraction during SSR/SSG.

    """

    noop: bool = True

    def extract_files(self, event: DOMEvent) -> list[LocalFile]:
        """Return an empty list during SSR/SSG.

        Args:
            event: Ignored DOM event.

        Returns:
            Always ``[]``.

        """
        return []

    def has_file_payload(self, event: DOMEvent) -> bool:
        """Return ``False`` during SSR/SSG.

        Args:
            event: Ignored DOM event.

        Returns:
            Always ``False``.

        """
        return False
