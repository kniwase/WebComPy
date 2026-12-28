"""Declarative component and global stylesheet compilation."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from webcompy.css._compiler import (
    _compile_class_rule,
    _format_declarations,
    _format_scalar,
    _normalize_property_name,
)

if TYPE_CHECKING:
    from webcompy.css._class import CssClass


class StyleSheet:
    """Declarative component stylesheet whose attributes compile to ``CssClass``.

    Public class attributes whose values are declaration mappings compile to
    deterministic ``wc-<hash8>`` ``CssClass`` attributes. Nested ``&:hover``
    / ``:focus-visible`` selectors, ``&`` parent references, and ``@media`` /
    ``@container`` / ``@supports`` blocks are supported. Methods, docstrings,
    and underscore-prefixed attributes are ignored.

    """

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Compile subclass declaration mappings into ``CssClass`` attributes.

        Args:
            **kwargs: Class creation keyword arguments forwarded to ``super``.

        """
        super().__init_subclass__(**kwargs)
        compiled: dict[str, CssClass] = {}
        for name, value in list(cls.__dict__.items()):
            if name.startswith("_"):
                continue
            if isinstance(value, (classmethod, staticmethod, property)) or callable(value):
                continue
            if not isinstance(value, Mapping):
                continue
            compiled[name] = _compile_class_rule(value)
        for name, css_class in compiled.items():
            setattr(cls, name, css_class)


def _is_declaration_map(value: Mapping[str, Any]) -> bool:
    return bool(value) and all(not isinstance(item, Mapping) for item in value.values())


def _is_selector_map(value: Mapping[str, Any]) -> bool:
    return bool(value) and all(isinstance(item, Mapping) for item in value.values())


def _compile_global_declaration_block(selector: str, declarations: Mapping[str, Any]) -> str:
    flat: dict[str, str] = {}
    for raw_key, raw_value in declarations.items():
        if not isinstance(raw_key, str):
            raise TypeError(f"global stylesheet property keys must be str (got {type(raw_key).__name__})")
        if isinstance(raw_value, Mapping):
            raise TypeError(f"global stylesheet declaration for {raw_key!r} under {selector!r} must be a scalar value")
        prop = _normalize_property_name(raw_key)
        flat[prop] = _format_scalar(raw_value, context=f"global stylesheet property {prop!r}")
    return f"{selector} {{ {_format_declarations(flat)} }}"


def _compile_global_selector_map(entries: Mapping[str, Any]) -> list[str]:
    blocks: list[str] = []
    for selector, value in entries.items():
        if not isinstance(selector, str) or not selector.strip():
            raise ValueError("global stylesheet selector keys must be non-empty strings")
        stripped = selector.strip()
        if not isinstance(value, Mapping):
            raise TypeError(f"global stylesheet rule for {stripped!r} must be a mapping (got {type(value).__name__})")
        if _is_selector_map(value):
            if stripped.startswith(("@media", "@supports", "@container", "@layer")):
                inner = _compile_global_selector_map(value)
                if inner:
                    blocks.append(f"{stripped} {{ {' '.join(inner)} }}")
                continue
            raise TypeError(
                f"global stylesheet rule for {stripped!r} does not support nested selectors "
                "(only @media, @supports, @container, and @layer may nest rules)"
            )
        blocks.append(_compile_global_declaration_block(stripped, value))
    return blocks


class GlobalStyleSheet:
    """Declarative application-wide stylesheet emitted verbatim in ``@layer app``.

    Public mapping attributes are interpreted as either selector-to-declaration
    maps (for example ``styles = {"body": {...}, "@font-face": {...}}``) or
    selector attributes whose value is a declaration mapping (for example
    ``body = {...}``). Selectors are emitted verbatim without class hashing.

    """

    _webcompy_global_css: str = ""
    _webcompy_global_blocks: tuple[str, ...] = ()
    _webcompy_own_global_blocks: tuple[str, ...] = ()

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Compile subclass selector mappings into global CSS text.

        Args:
            **kwargs: Class creation keyword arguments forwarded to ``super``.

        Raises:
            TypeError: If a public mapping attribute mixes declarations and
                nested selectors.

        """
        super().__init_subclass__(**kwargs)
        inherited_blocks: list[str] = []
        for base in reversed(cls.__mro__[1:]):
            if issubclass(base, GlobalStyleSheet) and base is not GlobalStyleSheet:
                inherited_blocks.extend(getattr(base, "_webcompy_own_global_blocks", ()))
        own_blocks: list[str] = []
        for name, value in list(cls.__dict__.items()):
            if name.startswith("_"):
                continue
            if isinstance(value, (classmethod, staticmethod, property)) or callable(value):
                continue
            if not isinstance(value, Mapping) or not value:
                continue
            if _is_selector_map(value):
                own_blocks.extend(_compile_global_selector_map(value))
            elif _is_declaration_map(value):
                own_blocks.append(_compile_global_declaration_block(name, value))
            else:
                raise TypeError(f"global stylesheet attribute {name!r} mixes declarations and nested selectors")
        cls._webcompy_own_global_blocks = tuple(own_blocks)
        cls._webcompy_global_blocks = tuple(inherited_blocks + own_blocks)
        cls._webcompy_global_css = " ".join(cls._webcompy_global_blocks)


def _compile_global_stylesheet(sheet: Any) -> str:
    """Compile a ``GlobalStyleSheet`` subclass or instance into CSS text.

    Args:
        sheet: A ``GlobalStyleSheet`` subclass or instance.

    Returns:
        Compiled CSS rules without the surrounding ``@layer app`` wrapper.

    Raises:
        TypeError: If ``sheet`` is not a ``GlobalStyleSheet`` subclass or
            instance.

    """
    if isinstance(sheet, type) and issubclass(sheet, GlobalStyleSheet):
        cls = sheet
    elif isinstance(sheet, GlobalStyleSheet):
        cls = type(sheet)
    else:
        raise TypeError(f"Expected a GlobalStyleSheet subclass or instance (got {type(sheet).__name__})")
    return getattr(cls, "_webcompy_global_css", "")


__all__ = ["GlobalStyleSheet", "StyleSheet"]
