"""Compilation of ``css()`` declarations and raw CSS blocks."""

from __future__ import annotations

from typing import Any

from webcompy.css._class import CssClass


class _CssApi:
    """Callable ``css`` entry point exposing ``css.raw()``."""

    def __call__(self, declarations: Any = None, /, **kwargs: Any) -> CssClass:
        """Compile declarations into a deterministic ``CssClass``.

        Args:
            declarations: Optional mapping of CSS property names to values.
            **kwargs: Additional CSS property declarations overriding the
                mapping.

        Returns:
            A deterministic ``CssClass`` token for the declarations.

        Raises:
            NotImplementedError: Always in the unimplemented stub.

        """
        raise NotImplementedError

    def raw(self, css_text: str) -> None:
        """Register a raw CSS block inside ``@layer app`` during render.

        Args:
            css_text: Raw CSS source to register.

        Raises:
            NotImplementedError: Always in the unimplemented stub.

        """
        raise NotImplementedError


css = _CssApi()

__all__ = ["css"]
