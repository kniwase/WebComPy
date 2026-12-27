"""Per-``RenderContext`` Critical CSS collection."""

from __future__ import annotations

from typing import Any


class CriticalCssCollector:
    """Collect ``webcompy.css`` rules referenced during one render context."""

    def collect_css_class(self, css_class: Any) -> None:
        """Record a referenced ``CssClass`` rule in first-seen order.

        Args:
            css_class: The referenced ``CssClass`` token.

        Raises:
            NotImplementedError: Always in the unimplemented stub.

        """
        raise NotImplementedError

    def collect_raw(self, css_text: str) -> None:
        """Record a raw CSS block inside ``@layer app``.

        Args:
            css_text: Raw CSS source to record.

        Raises:
            NotImplementedError: Always in the unimplemented stub.

        """
        raise NotImplementedError

    def collect_global(self, css_text: str) -> None:
        """Record compiled global stylesheet rules in first-seen order.

        Args:
            css_text: Compiled global CSS rules.

        Raises:
            NotImplementedError: Always in the unimplemented stub.

        """
        raise NotImplementedError

    def render_css(self) -> str:
        """Return the collected rules wrapped in ``@layer app``.

        Returns:
            The serialized CSS text, or an empty string when nothing was
            collected.

        Raises:
            NotImplementedError: Always in the unimplemented stub.

        """
        raise NotImplementedError


__all__ = ["CriticalCssCollector"]
