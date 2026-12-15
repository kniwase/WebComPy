"""Local file extraction port abstraction for DOM input and drop events."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from webcompy.files._local_file import LocalFile
    from webcompy.ports._dom import DOMEvent


class FilePort(ABC):
    """Port abstracting local file extraction from DOM ``change`` and ``drop`` events.

    Implementations wrap browser ``File`` handles into :class:`LocalFile`
    instances and inspect drag-event payload metadata. Server implementations
    set ``noop = True`` and return empty results.

    Attributes:
        noop: ``True`` on server/no-op ports so callers degrade cleanly during
            SSR and SSG.

    """

    noop: bool = False

    @abstractmethod
    def extract_files(self, event: DOMEvent) -> list[LocalFile]:
        """Extract local files attached to a DOM ``change`` or ``drop`` event.

        Args:
            event: DOM event received from an ``<input type="file">`` or drop target.

        Returns:
            List of wrapped :class:`LocalFile` objects (empty if none are present).

        """
        ...

    @abstractmethod
    def has_file_payload(self, event: DOMEvent) -> bool:
        """Return whether a DOM drag or input event carries or advertises files.

        Useful during ``dragenter`` and ``dragover`` handlers to ignore in-page
        text or link drags that do not contain filesystem files.

        Args:
            event: DOM event to inspect.

        Returns:
            ``True`` when the event carries or advertises files, otherwise ``False``.

        """
        ...
