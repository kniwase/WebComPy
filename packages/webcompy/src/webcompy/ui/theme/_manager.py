"""``ThemeManager``: reactive light/dark/system theme state with persistence."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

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

_VALID_PRESETS: tuple[ThemePreset, ...] = ("default", "slate", "scientific")
_VALID_DENSITIES: tuple[Density, ...] = ("comfortable", "compact")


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
        preset: Starting theme preset, or ``None`` to fall back to the
            app config preset, else the default preset.
        density: Starting density, or ``None`` to fall back to the
            app config density, else the default density.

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
        resolved_preset: Any = preset if preset is not None else _config_theme_value(app, "preset")
        resolved_density: Any = density if density is not None else _config_theme_value(app, "density")
        self._preset_signal: Signal[ThemePreset] = Signal(
            _validate_preset(resolved_preset if resolved_preset is not None else "default")
        )
        self._density_signal: Signal[Density] = Signal(
            _validate_density(resolved_density if resolved_density is not None else "comfortable")
        )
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
            ValueError: If ``preset`` is not a known theme preset.

        """
        self._preset_signal.value = _validate_preset(preset)

    def set_density(self, density: Density) -> None:
        """Set the active density.

        Args:
            density: Density to activate.

        Raises:
            ValueError: If ``density`` is not a known density.

        """
        self._density_signal.value = _validate_density(density)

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
                    _build_theme_pre_paint_style(
                        self._default_theme(),
                        preset=self.preset,
                        density=self.density,
                    ),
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
        return _render_theme_css(
            self._signal.value,
            preset=self._preset_signal.value,
            density=self._density_signal.value,
        )


def _validate_preset(preset: Any) -> ThemePreset:
    if preset not in _VALID_PRESETS:
        raise ValueError(f"Unknown theme preset: {preset!r}. Valid presets: {_VALID_PRESETS}")
    return cast("ThemePreset", preset)


def _validate_density(density: Any) -> Density:
    if density not in _VALID_DENSITIES:
        raise ValueError(f"Unknown theme density: {density!r}. Valid densities: {_VALID_DENSITIES}")
    return cast("Density", density)


def _config_theme_value(app: Any, key: str) -> Any:
    config = getattr(app, "_config", None)
    theme_cfg = getattr(config, "theme", None) if config is not None else None
    if isinstance(theme_cfg, dict) and key in theme_cfg:
        return theme_cfg[key]
    return None


def _render_theme_css(theme: Theme, preset: ThemePreset = "default", density: Density = "comfortable") -> str:
    from webcompy.ui.theme._tokens import (
        DARK_TOKENS,
        DENSITY_OVERRIDES,
        PRESET_DARK_OVERRIDES,
        PRESET_LIGHT_OVERRIDES,
        render_tokens_css,
    )

    valid_preset = _validate_preset(preset)
    valid_density = _validate_density(density)
    light_overrides: dict[str, str] = {
        **PRESET_LIGHT_OVERRIDES[valid_preset],
        **DENSITY_OVERRIDES[valid_density],
    }
    if theme is Theme.LIGHT:
        if not light_overrides:
            return ":root {\n  color-scheme: light;\n}"
        light_body = render_tokens_css(light_overrides, important=True)
        return f":root {{\n  color-scheme: light;\n  {light_body}\n}}"
    dark_tokens: dict[str, str] = {
        **DARK_TOKENS,
        **PRESET_DARK_OVERRIDES[valid_preset],
        **DENSITY_OVERRIDES[valid_density],
    }
    dark_body = render_tokens_css(dark_tokens, important=True)
    if theme is Theme.DARK:
        return f":root {{\n  color-scheme: dark;\n  {dark_body}\n}}"
    media_body = (
        f"@media (prefers-color-scheme: dark) {{\n  :root {{\n    color-scheme: dark;\n    {dark_body}\n  }}\n}}"
    )
    if not light_overrides:
        return media_body
    light_body = render_tokens_css(light_overrides, important=True)
    return f":root {{\n  color-scheme: light;\n  {light_body}\n}}\n{media_body}"


def _build_theme_pre_paint_style(
    default_theme: Theme,
    preset: ThemePreset = "default",
    density: Density = "comfortable",
) -> PrePaintStyle:
    from webcompy.app.styles import PrePaintStyle

    return PrePaintStyle(
        key=THEME_COOKIE_NAME,
        variants={
            theme.value: _render_theme_css(theme, preset=preset, density=density)
            for theme in (Theme.LIGHT, Theme.DARK, Theme.SYSTEM)
        },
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
