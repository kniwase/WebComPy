"""Declarative component and global stylesheet compilation."""

from __future__ import annotations

from typing import Any


class StyleSheet:
    """Declarative component stylesheet whose attributes compile to ``CssClass``."""

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Compile subclass declaration mappings into ``CssClass`` attributes.

        Args:
            **kwargs: Class creation keyword arguments forwarded to ``super``.

        """
        raise NotImplementedError


class GlobalStyleSheet:
    """Declarative application-wide stylesheet emitted verbatim in ``@layer app``."""

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Compile subclass selector mappings into global CSS text.

        Args:
            **kwargs: Class creation keyword arguments forwarded to ``super``.

        """
        raise NotImplementedError


def _compile_global_stylesheet(sheet: Any) -> str:
    """Compile a ``GlobalStyleSheet`` subclass or instance into CSS text.

    Args:
        sheet: A ``GlobalStyleSheet`` subclass or instance.

    Returns:
        Compiled CSS rules without the surrounding ``@layer app`` wrapper.

    Raises:
        NotImplementedError: Always in the unimplemented stub.

    """
    raise NotImplementedError


__all__ = ["GlobalStyleSheet", "StyleSheet"]
