"""Typed Python accessors for CSS design tokens."""

from __future__ import annotations

from typing import Final


class _ColorTokens:
    """Color design tokens."""

    bg: Final[str] = "var(--color-bg)"
    """Background color token."""

    bg_subtle: Final[str] = "var(--color-bg-subtle)"
    """Subtle background color token."""

    bg_elevated: Final[str] = "var(--color-bg-elevated)"
    """Elevated background color token."""

    bg_hover: Final[str] = "var(--color-bg-hover)"
    """Hover background color token."""

    bg_active: Final[str] = "var(--color-bg-active)"
    """Active background color token."""

    bg_code: Final[str] = "var(--color-bg-code)"
    """Code background color token."""

    bg_card: Final[str] = "var(--color-bg-card)"
    """Card background color token."""

    fg: Final[str] = "var(--color-fg)"
    """Foreground color token."""

    fg_muted: Final[str] = "var(--color-fg-muted)"
    """Muted foreground color token."""

    fg_subtle: Final[str] = "var(--color-fg-subtle)"
    """Subtle foreground color token."""

    link: Final[str] = "var(--color-link)"
    """Link color token."""

    link_hover: Final[str] = "var(--color-link-hover)"
    """Hovered link color token."""

    accent: Final[str] = "var(--color-accent)"
    """Accent color token."""

    on_accent: Final[str] = "var(--color-on-accent)"
    """Foreground color on accent token."""

    border: Final[str] = "var(--color-border)"
    """Border color token."""

    border_muted: Final[str] = "var(--color-border-muted)"
    """Muted border color token."""

    info: Final[str] = "var(--color-info)"
    """Info status color token."""

    info_fg: Final[str] = "var(--color-info-fg)"
    """Info status foreground color token."""

    info_subtle: Final[str] = "var(--color-info-subtle)"
    """Info status subtle background color token."""

    info_border: Final[str] = "var(--color-info-border)"
    """Info status border color token."""

    success: Final[str] = "var(--color-success)"
    """Success status color token."""

    success_fg: Final[str] = "var(--color-success-fg)"
    """Success status foreground color token."""

    success_subtle: Final[str] = "var(--color-success-subtle)"
    """Success status subtle background color token."""

    success_border: Final[str] = "var(--color-success-border)"
    """Success status border color token."""

    warning: Final[str] = "var(--color-warning)"
    """Warning status color token."""

    warning_fg: Final[str] = "var(--color-warning-fg)"
    """Warning status foreground color token."""

    warning_subtle: Final[str] = "var(--color-warning-subtle)"
    """Warning status subtle background color token."""

    warning_border: Final[str] = "var(--color-warning-border)"
    """Warning status border color token."""

    danger: Final[str] = "var(--color-danger)"
    """Danger status color token."""

    danger_fg: Final[str] = "var(--color-danger-fg)"
    """Danger status foreground color token."""

    danger_subtle: Final[str] = "var(--color-danger-subtle)"
    """Danger status subtle background color token."""

    danger_border: Final[str] = "var(--color-danger-border)"
    """Danger status border color token."""

    focus_ring: Final[str] = "var(--color-focus-ring)"
    """Focus ring color token."""


class _SpaceTokens:
    """Spacing design tokens."""

    s1: Final[str] = "var(--space-1)"
    """Spacing token 1."""

    s2: Final[str] = "var(--space-2)"
    """Spacing token 2."""

    s3: Final[str] = "var(--space-3)"
    """Spacing token 3."""

    s4: Final[str] = "var(--space-4)"
    """Spacing token 4."""

    s5: Final[str] = "var(--space-5)"
    """Spacing token 5."""

    s6: Final[str] = "var(--space-6)"
    """Spacing token 6."""

    s7: Final[str] = "var(--space-7)"
    """Spacing token 7."""

    s8: Final[str] = "var(--space-8)"
    """Spacing token 8."""


class _RadiusTokens:
    """Border radius design tokens."""

    sm: Final[str] = "var(--radius-sm)"
    """Small border radius token."""

    md: Final[str] = "var(--radius-md)"
    """Medium border radius token."""

    lg: Final[str] = "var(--radius-lg)"
    """Large border radius token."""


class _ShadowTokens:
    """Box shadow design tokens."""

    sm: Final[str] = "var(--shadow-sm)"
    """Small box shadow token."""

    md: Final[str] = "var(--shadow-md)"
    """Medium box shadow token."""

    lg: Final[str] = "var(--shadow-lg)"
    """Large box shadow token."""


class _FontTokens:
    """Typography design tokens."""

    size_sm: Final[str] = "var(--font-size-sm)"
    """Small font size token."""

    size_base: Final[str] = "var(--font-size-base)"
    """Base font size token."""

    size_lg: Final[str] = "var(--font-size-lg)"
    """Large font size token."""

    size_xl: Final[str] = "var(--font-size-xl)"
    """Extra-large font size token."""

    size_2xl: Final[str] = "var(--font-size-2xl)"
    """2x-large font size token."""

    sans: Final[str] = "var(--font-sans)"
    """Sans-serif font stack token."""

    mono: Final[str] = "var(--font-mono)"
    """Monospace font stack token."""


class _ZTokens:
    """Z-index design tokens."""

    base: Final[str] = "var(--z-base)"
    """Base z-index token."""

    dropdown: Final[str] = "var(--z-dropdown)"
    """Dropdown z-index token."""

    sticky: Final[str] = "var(--z-sticky)"
    """Sticky z-index token."""

    overlay: Final[str] = "var(--z-overlay)"
    """Overlay z-index token."""

    modal: Final[str] = "var(--z-modal)"
    """Modal z-index token."""

    popover: Final[str] = "var(--z-popover)"
    """Popover z-index token."""

    toast: Final[str] = "var(--z-toast)"
    """Toast z-index token."""

    tooltip: Final[str] = "var(--z-tooltip)"
    """Tooltip z-index token."""


class _ControlTokens:
    """Control sizing design tokens."""

    height_sm: Final[str] = "var(--control-height-sm)"
    """Small control height token."""

    height_md: Final[str] = "var(--control-height-md)"
    """Medium control height token."""

    height_lg: Final[str] = "var(--control-height-lg)"
    """Large control height token."""


class _ChartTokens:
    """Chart palette design tokens."""

    c1: Final[str] = "var(--color-chart-1)"
    """Chart palette token 1."""

    c2: Final[str] = "var(--color-chart-2)"
    """Chart palette token 2."""

    c3: Final[str] = "var(--color-chart-3)"
    """Chart palette token 3."""

    c4: Final[str] = "var(--color-chart-4)"
    """Chart palette token 4."""

    c5: Final[str] = "var(--color-chart-5)"
    """Chart palette token 5."""

    c6: Final[str] = "var(--color-chart-6)"
    """Chart palette token 6."""

    c7: Final[str] = "var(--color-chart-7)"
    """Chart palette token 7."""

    c8: Final[str] = "var(--color-chart-8)"
    """Chart palette token 8."""


class _SyntaxTokens:
    """Syntax highlighting design tokens."""

    kw: Final[str] = "var(--tok-kw)"
    """Keyword syntax token."""

    str: Final[str] = "var(--tok-str)"
    """String syntax token."""

    num: Final[str] = "var(--tok-num)"
    """Number syntax token."""

    comment: Final[str] = "var(--tok-comment)"
    """Comment syntax token."""

    fn: Final[str] = "var(--tok-fn)"
    """Function syntax token."""

    builtin: Final[str] = "var(--tok-builtin)"
    """Builtin syntax token."""

    decorator: Final[str] = "var(--tok-decorator)"
    """Decorator syntax token."""

    op: Final[str] = "var(--tok-op)"
    """Operator syntax token."""

    punct: Final[str] = "var(--tok-punct)"
    """Punctuation syntax token."""

    ident: Final[str] = "var(--tok-ident)"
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
