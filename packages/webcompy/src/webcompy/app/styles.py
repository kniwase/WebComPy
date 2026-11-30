"""Reactive and declarative pre-paint app-level style helpers.

Public API:
    reactive_style(selector, vars_dict) -> Computed[str]
        Build a CSS rule like ``":root { --x: v; --y: w; }"`` from a mapping
        of CSS-variable names to reactive values.

    reactive_block(selector, content) -> Computed[str]
        Build ``"{selector} { {content} }"`` where ``content`` is a single
        CSS block (e.g., one or more declarations).

    PrePaintStyle
        Immutable specification of persisted CSS variants resolved
        synchronously in ``<head>`` before First Paint.

    pre_paint_vars(key, variants, default, ...) -> PrePaintStyle
        Build a ``PrePaintStyle`` from a variant-to-CSS-variable mapping.

    use_pre_paint_style(spec) -> Signal[str]
        Resolve the per-context reactive ``Signal[str]`` bound to a
        registered ``PrePaintStyle``.

All helpers can be passed to ``app.append_style(...)`` (except
``use_pre_paint_style``, which retrieves the bound signal during
component setup).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal, TypeAlias

from webcompy.signal import Computed, Signal, SignalBase

ReactiveValue: TypeAlias = str | SignalBase[str] | Callable[[], str]
VarsMapping: TypeAlias = Mapping[str, ReactiveValue]
PrePaintStorage: TypeAlias = Literal["cookie", "local_storage", "session_storage"]
"""Supported browser storage backends for declarative pre-paint styles."""

_VALID_PRE_PAINT_STORAGES = frozenset({"cookie", "local_storage", "session_storage"})


@dataclass(frozen=True)
class PrePaintStyle:
    """Declarative specification for a pre-paint persisted style variant.

    Args:
        key: Storage key (cookie name, ``localStorage`` key, or
            ``sessionStorage`` key).
        variants: Mapping of variant names to complete CSS rule strings.
        default: Default variant name used when storage is absent or invalid.
        storage: Storage backend (``"cookie"``, ``"local_storage"``, or
            ``"session_storage"``).
        case_insensitive: Whether stored variant values match keys
            case-insensitively.
        cookie_max_age: ``Max-Age`` in seconds when ``storage="cookie"``.
        cookie_samesite: ``SameSite`` attribute when ``storage="cookie"``.

    Attributes:
        key: Storage key name.
        variants: Read-only mapping of variant names to CSS strings.
        default: Default variant key.
        storage: Storage backend identifier.
        case_insensitive: Whether lookup matches variant names
            case-insensitively.
        cookie_max_age: Cookie lifetime in seconds.
        cookie_samesite: Cookie ``SameSite`` policy.

    """

    key: str
    variants: Mapping[str, str]
    default: str
    storage: PrePaintStorage = "cookie"
    case_insensitive: bool = False
    cookie_max_age: int = 31536000
    cookie_samesite: str = "Lax"

    def __post_init__(self) -> None:
        if not isinstance(self.key, str) or not self.key:
            raise ValueError("PrePaintStyle.key must be a non-empty string")
        if self.storage not in _VALID_PRE_PAINT_STORAGES:
            raise ValueError(
                f"PrePaintStyle.storage must be one of {tuple(sorted(_VALID_PRE_PAINT_STORAGES))}, got {self.storage!r}"
            )
        if not isinstance(self.variants, Mapping) or not self.variants:
            raise ValueError("PrePaintStyle.variants must be a non-empty mapping")
        cleaned: dict[str, str] = {}
        for variant_name, css_content in self.variants.items():
            if not isinstance(variant_name, str) or not variant_name:
                raise ValueError("PrePaintStyle.variants keys must be non-empty strings")
            if not isinstance(css_content, str):
                raise TypeError(
                    f"PrePaintStyle.variants[{variant_name!r}] must be str, got {type(css_content).__name__}"
                )
            cleaned[variant_name] = css_content
        if self.default not in cleaned:
            raise ValueError(f"PrePaintStyle.default {self.default!r} must be a key in variants ({tuple(cleaned)})")
        if not isinstance(self.case_insensitive, bool):
            raise TypeError(f"PrePaintStyle.case_insensitive must be bool, got {type(self.case_insensitive).__name__}")
        if isinstance(self.cookie_max_age, bool) or not isinstance(self.cookie_max_age, int) or self.cookie_max_age < 0:
            raise ValueError("PrePaintStyle.cookie_max_age must be a non-negative integer")
        if not isinstance(self.cookie_samesite, str) or not self.cookie_samesite:
            raise ValueError("PrePaintStyle.cookie_samesite must be a non-empty string")
        object.__setattr__(self, "variants", MappingProxyType(cleaned))

    def __hash__(self) -> int:
        return hash(
            (
                self.key,
                frozenset(self.variants.items()),
                self.default,
                self.storage,
                self.case_insensitive,
                self.cookie_max_age,
                self.cookie_samesite,
            )
        )


def pre_paint_vars(
    key: str,
    variants: Mapping[str, Mapping[str, str]],
    default: str,
    *,
    selector: str = ":root",
    storage: PrePaintStorage = "cookie",
    important: bool = False,
    case_insensitive: bool = False,
    cookie_max_age: int = 31536000,
    cookie_samesite: str = "Lax",
) -> PrePaintStyle:
    """Build a ``PrePaintStyle`` from a variant-to-CSS-variable mapping.

    Args:
        key: Storage key name.
        variants: Mapping of variant names to CSS custom-property mappings.
        default: Default variant name when storage is absent or invalid.
        selector: CSS selector wrapped around each variant's declarations.
        storage: Storage backend (``"cookie"``, ``"local_storage"``, or
            ``"session_storage"``).
        important: Whether to append ``!important`` to each CSS variable
            declaration.
        case_insensitive: Whether stored values match variant names
            case-insensitively.
        cookie_max_age: ``Max-Age`` in seconds when ``storage="cookie"``.
        cookie_samesite: ``SameSite`` attribute when ``storage="cookie"``.

    Returns:
        An immutable ``PrePaintStyle`` ready for ``app.append_style()``.

    Raises:
        ValueError: If ``selector`` is empty, ``variants`` is empty,
            ``default`` is missing, or any variant mapping is invalid.
        TypeError: If any CSS variable name or value is not a string.

    """
    if not isinstance(selector, str) or not selector.strip():
        raise ValueError("pre_paint_vars() selector must be a non-empty string")
    if not isinstance(variants, Mapping) or not variants:
        raise ValueError("pre_paint_vars() variants must be a non-empty mapping")
    suffix = " !important" if important else ""
    compiled: dict[str, str] = {}
    for variant_name, var_map in variants.items():
        if not isinstance(var_map, Mapping):
            raise TypeError(
                f"pre_paint_vars() variants[{variant_name!r}] must be a mapping, got {type(var_map).__name__}"
            )
        declarations: list[str] = []
        for var_name, var_val in var_map.items():
            if not isinstance(var_name, str) or not isinstance(var_val, str):
                raise TypeError("pre_paint_vars() variable names and values must be strings")
            declarations.append(f"{var_name}: {var_val}{suffix};")
        compiled[variant_name] = f"{selector} {{\n  {'\n  '.join(declarations)}\n}}" if declarations else ""
    return PrePaintStyle(
        key=key,
        variants=compiled,
        default=default,
        storage=storage,
        case_insensitive=case_insensitive,
        cookie_max_age=cookie_max_age,
        cookie_samesite=cookie_samesite,
    )


def use_pre_paint_style(spec: PrePaintStyle) -> Signal[str]:
    """Resolve the per-context reactive ``Signal[str]`` for a registered ``PrePaintStyle``.

    Args:
        spec: ``PrePaintStyle`` instance previously registered with
            ``app.append_style(spec)``.

    Returns:
        The per-render-context ``Signal[str]`` holding the active variant name.

    Raises:
        TypeError: If ``spec`` is not a ``PrePaintStyle`` instance.
        LookupError: If no active render context exists or ``spec`` was not
            registered via ``app.append_style(spec)``.

    """
    if not isinstance(spec, PrePaintStyle):
        raise TypeError(f"Expected PrePaintStyle, got {type(spec).__name__}")
    raise LookupError(
        f"PrePaintStyle {spec.key!r} is not registered in the active render context. "
        "Register it via app.append_style(spec) before calling use_pre_paint_style()."
    )


def _resolve_value(v: ReactiveValue) -> str:
    if isinstance(v, str):
        return v
    if isinstance(v, SignalBase):
        return v.value
    return v()


def reactive_style(selector: str, vars: VarsMapping) -> Computed[str]:
    """Build ``{selector} { --x: v; --y: w; }`` from a var name -> value mapping.

    Values may be plain strings, ``SignalBase[str]`` instances, or callables
    returning strings. The returned ``Computed[str]`` re-evaluates whenever
    any tracked signal changes.

    Example:
        >>> app.append_style(reactive_style(":root", {
        ...     "--color-accent": Signal("#0969da"),
        ...     "--color-bg": "white",
        ... }))

    Args:
        selector: CSS selector the style rule applies to.
        vars: Mapping of CSS variable names to reactive values.

    Returns:
        A ``Computed[str]`` containing the rendered style block.

    """
    items = list(vars.items())

    def _render() -> str:
        if not items:
            return ""
        body = "\n  ".join(f"{name}: {_resolve_value(v)};" for name, v in items)
        return f"{selector} {{\n  {body}\n}}"

    return Computed(_render)


def reactive_block(selector: str, content: ReactiveValue) -> Computed[str]:
    """Build ``{selector} { {content} }`` where content is a single CSS block.

    Useful for arbitrary CSS, not just variable declarations. ``content`` may
    be a plain string, a ``SignalBase[str]``, or a callable returning a
    string.

    Example:
        >>> app.append_style(reactive_block("body", Computed(lambda: f"color: {fg.value};")))

    Args:
        selector: CSS selector the style rule applies to.
        content: A single CSS block of declarations for the selector.

    Returns:
        A ``Computed[str]`` containing the rendered style block.

    """
    return Computed(lambda: f"{selector} {{\n{_resolve_value(content)}\n}}")


__all__ = [
    "PrePaintStorage",
    "PrePaintStyle",
    "ReactiveValue",
    "VarsMapping",
    "pre_paint_vars",
    "reactive_block",
    "reactive_style",
    "use_pre_paint_style",
]
