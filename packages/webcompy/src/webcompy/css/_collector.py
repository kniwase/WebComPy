"""Per-``RenderContext`` Critical CSS collection."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from typing import Any

from webcompy.css._class import CssClass
from webcompy.css._keyframes import _collect_referenced_keyframes

_CLOSING_STYLE_RE = re.compile(r"</(style)", re.IGNORECASE)
_RULE_MARKER_RE = re.compile(r"/\*wc:([0-9a-f]{16})\*/")


def _rule_marker_id(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def _escape_style_text(css: str) -> str:
    return _CLOSING_STYLE_RE.sub(lambda match: f"<\\/{match.group(1)}", css)


class CriticalCssCollector:
    """Collect ``webcompy.css`` rules referenced during one render context."""

    def __init__(self) -> None:
        self._rules: dict[str, str] = {}
        self._keyframes: dict[str, str] = {}
        self._listeners: list[Callable[[], None]] = []

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Register a callback invoked when a new rule is collected.

        Args:
            listener: Zero-argument callback notified after a new rule is
                added to the collector.

        Returns:
            A callable that removes the listener.

        """
        self._listeners.append(listener)

        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    def _notify_listeners(self) -> None:
        for listener in tuple(self._listeners):
            listener()

    def collect_css_class(self, css_class: Any) -> None:
        """Record a referenced ``CssClass`` rule in first-seen order.

        Args:
            css_class: The referenced ``CssClass`` token.

        """
        if not isinstance(css_class, CssClass):
            return
        token = str(css_class)
        if not token:
            return
        rule_css = getattr(css_class, "_rule_css", "")
        if not rule_css:
            return
        self._add_rule(f"class:{token}", rule_css)

    def collect_raw(self, css_text: str) -> None:
        """Record a raw CSS block inside ``@layer app``.

        Args:
            css_text: Raw CSS source to record.

        """
        stripped = css_text.strip()
        if not stripped:
            return
        digest = hashlib.sha256(stripped.encode("utf-8")).hexdigest()[:16]
        self._add_rule(f"raw:{digest}", stripped)

    def collect_global(self, css_text: str) -> None:
        """Record compiled global stylesheet rules in first-seen order.

        Args:
            css_text: Compiled global CSS rules.

        """
        stripped = css_text.strip()
        if not stripped:
            return
        digest = hashlib.sha256(stripped.encode("utf-8")).hexdigest()[:16]
        self._add_rule(f"global:{digest}", stripped)

    def _add_rule(self, key: str, body: str) -> None:
        if key in self._rules:
            return
        self._rules[key] = body
        for name, keyframes_css in _collect_referenced_keyframes(body):
            kf_key = f"keyframes:{name}"
            if kf_key not in self._rules:
                self._rules[kf_key] = keyframes_css
        self._notify_listeners()

    def has_rules(self) -> bool:
        """Return whether any rule has been collected.

        Returns:
            ``True`` when at least one rule is present.

        """
        return bool(self._rules)

    def render_css(self) -> str:
        """Return the collected rules wrapped in ``@layer app``.

        Returns:
            The serialized CSS text, or an empty string when nothing was
            collected.

        """
        if not self._rules:
            return ""
        body = " ".join(f"/*wc:{_rule_marker_id(key)}*/ {rule}" for key, rule in self._rules.items())
        return f"@layer app {{ {body} }}"

    def render_css_with_existing(self, existing_css: str) -> str:
        """Merge collected rules with already-emitted style text.

        Rules whose marker key already appears in ``existing_css`` are not
        emitted again; newly collected rules are appended in a fresh
        ``@layer app`` block. When ``existing_css`` contains no rule markers,
        exact body matching is used as a fallback.

        Args:
            existing_css: Existing ``<style data-webcompy-css>`` text.

        Returns:
            The resulting CSS text preserving adopted rules.

        """
        if not self._rules:
            return existing_css
        if not existing_css:
            return self.render_css()
        adopted_keys = set(_RULE_MARKER_RE.findall(existing_css))
        if adopted_keys:
            missing = [
                f"/*wc:{_rule_marker_id(key)}*/ {body}"
                for key, body in self._rules.items()
                if _rule_marker_id(key) not in adopted_keys
            ]
        else:
            missing = [
                f"/*wc:{_rule_marker_id(key)}*/ {body}"
                for key, body in self._rules.items()
                if body not in existing_css and _escape_style_text(body) not in existing_css
            ]
        if not missing:
            return existing_css
        return f"{existing_css} @layer app {{ {' '.join(missing)} }}"


def _get_active_collector() -> CriticalCssCollector | None:
    from webcompy.di import inject
    from webcompy.di._keys import _CRITICAL_CSS_KEY

    collector = inject(_CRITICAL_CSS_KEY, default=None)
    return collector if isinstance(collector, CriticalCssCollector) else None


def _record_css_class(css_class: Any) -> None:
    if not isinstance(css_class, CssClass):
        return
    collector = _get_active_collector()
    if collector is not None:
        collector.collect_css_class(css_class)


def _record_css_refs(refs: Any) -> None:
    if not refs:
        return
    collector = _get_active_collector()
    if collector is None:
        return
    for css_class in refs:
        if isinstance(css_class, CssClass):
            collector.collect_css_class(css_class)


__all__ = ["CriticalCssCollector"]
