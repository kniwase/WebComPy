"""Shared helpers for ``ClassValue``-based UI component class hooks."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from webcompy.elements._dsl import ClassValue, _compile_cls_attr


def reject_legacy_class_props(props: Mapping[str, Any]) -> None:
    """Reject legacy ``class_name`` and ``class_*`` props with ``TypeError``.

    Args:
        props: Component props mapping to validate.

    Raises:
        TypeError: If a legacy ``class_name`` or ``class_<part>`` prop key is
            present.

    """
    for key in props:
        if isinstance(key, str) and (key == "class_name" or key.startswith("class_")):
            raise TypeError(
                f"Legacy class prop {key!r} is not supported; use 'cls' or 'cls_<part>' ClassValue props instead"
            )


def cls_attr(base: str, *values: ClassValue) -> Any:
    """Compose base classes with user ``ClassValue`` values in order.

    Args:
        base: Space-separated base class names placed first.
        *values: Additional ``ClassValue`` fragments placed after ``base``
            in order, such as themed defaults and user classes.

    Returns:
        A static class string or a reactive computed class attribute value.

    """
    combined: ClassValue = list(values) if values else None
    return _compile_cls_attr(base, combined)


__all__ = ["cls_attr", "reject_legacy_class_props"]
