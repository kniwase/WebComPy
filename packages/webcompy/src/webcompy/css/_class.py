"""Deterministic content-hashed CSS class tokens."""

from __future__ import annotations

from typing import Any


def _restore_css_class(value: str, rule_css: str) -> CssClass:
    return CssClass(value, rule_css=rule_css)


class CssClass(str):
    """Immutable content-hashed CSS class token with attached rule metadata.

    Args:
        value: The ``wc-<hash8>`` class token (empty string for empty rules).
        rule_css: Compiled CSS rule body emitted when referenced during render.

    """

    __slots__ = ("_rule_css", "_rule_id")

    def __new__(cls, value: str = "", *, rule_css: str = "") -> CssClass:
        """Create a content-hashed CSS class token.

        Args:
            value: The class token string.
            rule_css: Compiled CSS rule body associated with the token.

        Returns:
            A new ``CssClass`` instance.

        """
        instance = super().__new__(cls, str(value))
        object.__setattr__(instance, "_rule_id", str(value))
        object.__setattr__(instance, "_rule_css", str(rule_css))
        return instance

    @property
    def _token(self) -> str:
        return str(self)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("CssClass instances are immutable")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("CssClass instances are immutable")

    def __copy__(self) -> CssClass:
        return self

    def __deepcopy__(self, memo: dict[int, Any]) -> CssClass:
        return self

    def __reduce__(self) -> tuple[Any, tuple[str, str]]:
        return (_restore_css_class, (str(self), self._rule_css))


__all__ = ["CssClass"]
