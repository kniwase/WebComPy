"""Client-side clipboard port abstraction."""

from __future__ import annotations

from abc import ABC, abstractmethod


class ClipboardPort(ABC):
    """Port abstracting browser-safe clipboard text writes.

    Implementations write text to the system clipboard while degrading
    cleanly during SSR and SSG. Server implementations set ``noop = True``
    and resolve without performing any I/O.

    Attributes:
        noop: ``True`` on server/no-op ports so callers degrade cleanly during
            SSR and SSG.

    """

    noop: bool = False

    @abstractmethod
    async def write_text(self, text: str) -> None:
        """Write text to the clipboard.

        Args:
            text: Text to place on the clipboard.

        """
        ...
