"""Server-side no-op ``ClipboardPort`` for SSR and SSG."""

from __future__ import annotations

from webcompy.ports._clipboard import ClipboardPort


class ServerClipboardPort(ClipboardPort):
    """Server-side ``ClipboardPort`` that degrades to a marked no-op during SSR/SSG.

    Attributes:
        noop: Always ``True`` so callers skip clipboard writes during SSR/SSG.

    """

    noop: bool = True

    async def write_text(self, text: str) -> None:
        """Resolve without performing any I/O during SSR/SSG.

        Args:
            text: Ignored text payload.

        """
        return None
