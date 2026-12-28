"""Typed Python accessors for CSS design tokens."""

from __future__ import annotations

from typing import Final


class _ColorTokens:
    """Color design tokens."""

    bg: Final[str] = ""
    """Background color token."""

    bg_subtle: Final[str] = ""
    """Subtle background color token."""

    bg_elevated: Final[str] = ""
    """Elevated background color token."""

    bg_hover: Final[str] = ""
    """Hover background color token."""

    bg_active: Final[str] = ""
    """Active background color token."""

    bg_code: Final[str] = ""
    """Code background color token."""

    bg_card: Final[str] = ""
    """Card background color token."""

    fg: Final[str] = ""
    """Foreground color token."""

    fg_muted: Final[str] = ""
    """Muted foreground color token."""

    fg_subtle: Final[str] = ""
    """Subtle foreground color token."""

    link: Final[str] = ""
    """Link color token."""

    link_hover: Final[str] = ""
    """Hovered link color token."""

    accent: Final[str] = ""
    """Accent color token."""

    on_accent: Final[str] = ""
    """Foreground color on accent token."""

    border: Final[str] = ""
    """Border color token."""

    border_muted: Final[str] = ""
    """Muted border color token."""

    info: Final[str] = ""
    """Info status color token."""

    info_fg: Final[str] = ""
    """Info status foreground color token."""

    info_subtle: Final[str] = ""
    """Info status subtle background color token."""

    info_border: Final[str] = ""
    """Info status border color token."""

    success: Final[str] = ""
    """Success status color token."""

    success_fg: Final[str] = ""
    """Success status foreground color token."""

    success_subtle: Final[str] = ""
    """Success status subtle background color token."""

    success_border: Final[str] = ""
    """Success status border color token."""

    warning: Final[str] = ""
    """Warning status color token."""

    warning_fg: Final[str] = ""
    """Warning status foreground color token."""

    warning_subtle: Final[str] = ""
    """Warning status subtle background color token."""

    warning_border: Final[str] = ""
    """Warning status border color token."""

    danger: Final[str] = ""
    """Danger status color token."""

    danger_fg: Final[str] = ""
    """Danger status foreground color token."""

    danger_subtle: Final[str] = ""
    """Danger status subtle background color token."""

    danger_border: Final[str] = ""
    """Danger status border color token."""

    focus_ring: Final[str] = ""
    """Focus ring color token."""


class _SpaceTokens:
    """Spacing design tokens."""

    s1: Final[str] = ""
    """Spacing token 1."""

    s2: Final[str] = ""
    """Spacing token 2."""

    s3: Final[str] = ""
    """Spacing token 3."""

    s4: Final[str] = ""
    """Spacing token 4."""

    s5: Final[str] = ""
    """Spacing token 5."""

    s6: Final[str] = ""
    """Spacing token 6."""

    s7: Final[str] = ""
    """Spacing token 7."""

    s8: Final[str] = ""
    """Spacing token 8."""


class _RadiusTokens:
    """Border radius design tokens."""

    sm: Final[str] = ""
    """Small border radius token."""

    md: Final[str] = ""
    """Medium border radius token."""

    lg: Final[str] = ""
    """Large border radius token."""


class _ShadowTokens:
    """Box shadow design tokens."""

    sm: Final[str] = ""
    """Small box shadow token."""

    md: Final[str] = ""
    """Medium box shadow token."""

    lg: Final[str] = ""
    """Large box shadow token."""


class _FontTokens:
    """Typography design tokens."""

    size_sm: Final[str] = ""
    """Small font size token."""

    size_base: Final[str] = ""
    """Base font size token."""

    size_lg: Final[str] = ""
    """Large font size token."""

    size_xl: Final[str] = ""
    """Extra-large font size token."""

    size_2xl: Final[str] = ""
    """2x-large font size token."""

    sans: Final[str] = ""
    """Sans-serif font stack token."""

    mono: Final[str] = ""
    """Monospace font stack token."""


class _ZTokens:
    """Z-index design tokens."""

    base: Final[str] = ""
    """Base z-index token."""

    dropdown: Final[str] = ""
    """Dropdown z-index token."""

    sticky: Final[str] = ""
    """Sticky z-index token."""

    overlay: Final[str] = ""
    """Overlay z-index token."""

    modal: Final[str] = ""
    """Modal z-index token."""

    popover: Final[str] = ""
    """Popover z-index token."""

    toast: Final[str] = ""
    """Toast z-index token."""

    tooltip: Final[str] = ""
    """Tooltip z-index token."""


class _ControlTokens:
    """Control sizing design tokens."""

    height_sm: Final[str] = ""
    """Small control height token."""

    height_md: Final[str] = ""
    """Medium control height token."""

    height_lg: Final[str] = ""
    """Large control height token."""


class _ChartTokens:
    """Chart palette design tokens."""

    c1: Final[str] = ""
    """Chart palette token 1."""

    c2: Final[str] = ""
    """Chart palette token 2."""

    c3: Final[str] = ""
    """Chart palette token 3."""

    c4: Final[str] = ""
    """Chart palette token 4."""

    c5: Final[str] = ""
    """Chart palette token 5."""

    c6: Final[str] = ""
    """Chart palette token 6."""

    c7: Final[str] = ""
    """Chart palette token 7."""

    c8: Final[str] = ""
    """Chart palette token 8."""


class _SyntaxTokens:
    """Syntax highlighting design tokens."""

    kw: Final[str] = ""
    """Keyword syntax token."""

    str: Final[str] = ""
    """String syntax token."""

    num: Final[str] = ""
    """Number syntax token."""

    comment: Final[str] = ""
    """Comment syntax token."""

    fn: Final[str] = ""
    """Function syntax token."""

    builtin: Final[str] = ""
    """Builtin syntax token."""

    decorator: Final[str] = ""
    """Decorator syntax token."""

    op: Final[str] = ""
    """Operator syntax token."""

    punct: Final[str] = ""
    """Punctuation syntax token."""

    ident: Final[str] = ""
    """Identifier syntax token."""


class Tokens:
    """Container exposing typed CSS design token namespaces.

    Attributes:
        color: Color token namespace.
        space: Spacing token namespace.
        radius: Border radius token namespace.
        shadow: Box shadow token namespace.
        font: Typography token namespace.
        z: Z-index token namespace.
        control: Control sizing token namespace.
        chart: Chart palette token namespace.
        syntax: Syntax highlighting token namespace.

    """

    color: Final[type[_ColorTokens]] = _ColorTokens
    """Color token namespace."""

    space: Final[type[_SpaceTokens]] = _SpaceTokens
    """Spacing token namespace."""

    radius: Final[type[_RadiusTokens]] = _RadiusTokens
    """Border radius token namespace."""

    shadow: Final[type[_ShadowTokens]] = _ShadowTokens
    """Box shadow token namespace."""

    font: Final[type[_FontTokens]] = _FontTokens
    """Typography token namespace."""

    z: Final[type[_ZTokens]] = _ZTokens
    """Z-index token namespace."""

    control: Final[type[_ControlTokens]] = _ControlTokens
    """Control sizing token namespace."""

    chart: Final[type[_ChartTokens]] = _ChartTokens
    """Chart palette token namespace."""

    syntax: Final[type[_SyntaxTokens]] = _SyntaxTokens
    """Syntax highlighting token namespace."""


__all__ = ["Tokens"]
