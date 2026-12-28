"""``ThemeManager``: reactive light/dark/system theme state with persistence."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from webcompy.di import inject
from webcompy.exception import WebComPyException
from webcompy.ports._keys import MEDIA_QUERY_PORT_KEY
from webcompy.signal import Signal
from webcompy.signal._readonly import ReadonlySignal, readonly
from webcompy.ui.theme._cookie import (
    write_theme_cookie_value,
)
from webcompy.ui.theme._theme import THEME_COOKIE_NAME, Density, Theme, ThemePreset

if TYPE_CHECKING:
    from webcompy.app._app import WebComPyApp
    from webcompy.app.styles import PrePaintStyle


class ThemeManager:
    """Reactive theme state holding a ``Signal[Theme]`` and a derived CSS style.

    The derived style emits explicit ``color-scheme`` declarations and
    dark-token overrides for the active theme, registered with the app
    via ``register_style``. Theme changes are persisted through the theme
    cookie unless persistence is disabled in the app configuration.

    Args:
        app: Owning application, used to register the reactive style.
        render_context: Active render context.
        initial: Starting preference; a ``Theme`` member, a matching
            string, or any other value normalized to ``Theme.SYSTEM``.
        preset: Starting theme preset, or ``None`` for the default preset.
        density: Starting density, or ``None`` for the default density.

    Attributes:
        signal: Reactive signal holding the current theme.
        value: Current theme.
        preset_signal: Read-only reactive view of the active preset.
        density_signal: Read-only reactive view of the active density.
        preset: Active theme preset.
        density: Active density.

    """

    def __init__(
        self,
        app: WebComPyApp,
        render_context: Any,
        initial: Theme,
        preset: ThemePreset | None = None,
        density: Density | None = None,
    ) -> None:
        self._app = app
        self._render_context = render_context
        self._signal: Signal[Theme] = Signal(_normalize_initial(initial))
        self._preset_signal: Signal[ThemePreset] = Signal(preset if preset is not None else "default")
        self._density_signal: Signal[Density] = Signal(density if density is not None else "comfortable")
        self._preset_readonly: ReadonlySignal[ThemePreset] = readonly(self._preset_signal)
        self._density_readonly: ReadonlySignal[Density] = readonly(self._density_signal)
        from webcompy.signal import Computed

        self._css = Computed(self._build_theme_css)

    @property
    def signal(self) -> Signal[Theme]:
        """Reactive signal holding the current theme."""
        return self._signal

    @property
    def value(self) -> Theme:
        """Current theme."""
        return self._signal.value

    @property
    def preset_signal(self) -> ReadonlySignal[ThemePreset]:
        """Read-only reactive view of the active preset."""
        return self._preset_readonly

    @property
    def density_signal(self) -> ReadonlySignal[Density]:
        """Read-only reactive view of the active density."""
        return self._density_readonly

    @property
    def preset(self) -> ThemePreset:
        """Active theme preset."""
        return self._preset_signal.value

    @property
    def density(self) -> Density:
        """Active density."""
        return self._density_signal.value

    def set_preset(self, preset: ThemePreset) -> None:
        """Set the active preset.

        Args:
            preset: Preset to activate.

        Raises:
            NotImplementedError: Always in this stub.

        """
        raise NotImplementedError("Red stub")

    def set_density(self, density: Density) -> None:
        """Set the active density.

        Args:
            density: Density to activate.

        Raises:
            NotImplementedError: Always in this stub.

        """
        raise NotImplementedError("Red stub")

    def register_style(self) -> None:
        """Register the reactive theme CSS with the app.

        The reactive style is queued via ``app.append_style``; if the
        head element has not been built yet, the registration is held
        in ``_deferred_ops`` and replayed once the head is available.
        When cookie persistence is enabled on a full render context, a
        matching pre-paint style descriptor is attached via the render
        context so persisted cookie themes apply synchronously before
        first paint.
        """
        self._app.append_style(self._css)
        if self._is_persist_enabled():
            attach = getattr(self._render_context, "_attach_pre_paint_binding_for_style", None)
            if attach is not None:
                attach(
                    self._css,
                    _build_theme_pre_paint_style(self._default_theme()),
                    self._signal.value.value,
                )

    def set(self, theme: Theme) -> None:
        """Set the active theme and persist it when persistence is enabled.

        Args:
            theme: Theme to activate.

        """
        self._signal.value = theme
        if self._is_persist_enabled():
            write_theme_cookie_value(theme)

    def _default_theme(self) -> Theme:
        config = getattr(self._app, "_config", None)
        theme_cfg = getattr(config, "theme", None) if config is not None else None
        if isinstance(theme_cfg, dict) and "default" in theme_cfg:
            return _normalize_initial(theme_cfg["default"])
        return Theme.SYSTEM

    def _is_persist_enabled(self) -> bool:
        config = getattr(self._app, "_config", None)
        if config is None:
            return True
        theme_cfg = getattr(config, "theme", None)
        if theme_cfg is None:
            return True
        return bool(theme_cfg.get("persist", True))

    def toggle(self) -> None:
        """Toggle light and dark, resolving ``SYSTEM`` against the OS preference."""
        self.set(self._resolved_toggle_target())

    def cycle(self) -> None:
        """Advance the theme through light, dark, then system, wrapping around."""
        order: tuple[Theme, ...] = (Theme.LIGHT, Theme.DARK, Theme.SYSTEM)
        current = self._signal.value
        try:
            idx = order.index(current)
        except ValueError:
            idx = 0
        next_theme = order[(idx + 1) % len(order)]
        self.set(next_theme)

    def _resolved_toggle_target(self) -> Theme:
        current = self._signal.value
        if current is not Theme.SYSTEM:
            return Theme.DARK if current is Theme.LIGHT else Theme.LIGHT
        preferred = _system_preferred_theme()
        return Theme.LIGHT if preferred is Theme.DARK else Theme.DARK

    def _apply_without_persist(self, theme: Theme) -> None:
        self._signal.value = theme

    def _build_theme_css(self) -> str:
        return _render_theme_css(self._signal.value)


def _render_theme_css(theme: Theme) -> str:
    from webcompy.ui.theme._tokens import DARK_TOKENS, render_tokens_css

    if theme is Theme.LIGHT:
        return ":root {\n  color-scheme: light;\n}"
    dark_body = render_tokens_css(DARK_TOKENS, important=True)
    if theme is Theme.DARK:
        return f":root {{\n  color-scheme: dark;\n  {dark_body}\n}}"
    return f"@media (prefers-color-scheme: dark) {{\n  :root {{\n    color-scheme: dark;\n    {dark_body}\n  }}\n}}"


def _build_theme_pre_paint_style(default_theme: Theme) -> PrePaintStyle:
    from webcompy.app.styles import PrePaintStyle

    return PrePaintStyle(
        key=THEME_COOKIE_NAME,
        variants={theme.value: _render_theme_css(theme) for theme in (Theme.LIGHT, Theme.DARK, Theme.SYSTEM)},
        default=default_theme.value,
        storage="cookie",
        case_insensitive=True,
    )


def _normalize_initial(initial: Any) -> Theme:
    if isinstance(initial, Theme):
        return initial
    if isinstance(initial, str):
        try:
            return Theme(initial.lower())
        except ValueError:
            return Theme.SYSTEM
    return Theme.SYSTEM


def _system_preferred_theme() -> Theme:
    port = inject(MEDIA_QUERY_PORT_KEY, default=None)
    if port is None:
        return Theme.LIGHT
    if not hasattr(port, "prefers_dark"):
        raise WebComPyException("MEDIA_QUERY_PORT_KEY resolved to an object that does not implement prefers_dark()")
    return Theme.DARK if port.prefers_dark() else Theme.LIGHT
