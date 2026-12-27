"""Deterministic content-hashed CSS class tokens."""

from __future__ import annotations


class CssClass(str):
    """Immutable content-hashed CSS class token with attached rule metadata.

    Args:
        value: The ``wc-<hash8>`` class token (empty string for empty rules).
        rule_css: Compiled CSS rule body emitted when referenced during render.

    """

    def __new__(cls, value: str = "", *, rule_css: str = "") -> CssClass:
        """Create a content-hashed CSS class token.

        Args:
            value: The class token string.
            rule_css: Compiled CSS rule body associated with the token.

        Returns:
            A new ``CssClass`` instance.

        Raises:
            NotImplementedError: Always in the unimplemented stub.

        """
        raise NotImplementedError


__all__ = ["CssClass"]
