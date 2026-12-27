"""Compilation of ``css()`` declarations and raw CSS blocks."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from webcompy.css._class import CssClass

_SCALAR_TYPES = (str, int, float)


def _normalize_property_name(name: str) -> str:
    if name.startswith("--"):
        return name
    return name.replace("_", "-")


def _format_scalar(value: Any, *, context: str) -> str:
    if isinstance(value, bool) or not isinstance(value, _SCALAR_TYPES):
        raise TypeError(f"{context} must be str, int, or float (got {type(value).__name__})")
    return str(value).strip()


def _canonical_style_node(style: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(style, Mapping):
        raise TypeError(f"style declarations must be a mapping (got {type(style).__name__})")
    normalized: dict[str, Any] = {}
    for raw_key, raw_value in style.items():
        if not isinstance(raw_key, str):
            raise TypeError(f"style property keys must be str (got {type(raw_key).__name__})")
        if isinstance(raw_value, Mapping):
            nested_key = raw_key.strip()
            if not nested_key:
                raise ValueError("style selector keys must be non-empty strings")
            normalized[nested_key] = _canonical_style_node(raw_value)
        else:
            prop = _normalize_property_name(raw_key)
            if not prop:
                raise ValueError("style property names must be non-empty strings")
            normalized[prop] = _format_scalar(raw_value, context=f"style property {prop!r}")
    return {key: normalized[key] for key in sorted(normalized)}


def _canonical_json(node: Any) -> str:
    return json.dumps(node, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _hash_node(node: Any) -> str:
    return hashlib.sha256(_canonical_json(node).encode("utf-8")).hexdigest()[:8]


def _format_declarations(declarations: Mapping[str, str]) -> str:
    return " ".join(f"{key}: {value};" for key, value in sorted(declarations.items()))


def _resolve_nested_selector(selector: str, nested_key: str) -> str:
    key = nested_key.strip()
    if "&" in key:
        return key.replace("&", selector)
    if key.startswith(":"):
        return f"{selector}{key}"
    if key.startswith((">", "+", "~")):
        return f"{selector} {key}"
    return f"{selector} {key}"


def _render_style_node(selector: str, node: Mapping[str, Any]) -> list[str]:
    declarations: dict[str, str] = {}
    nested: dict[str, Mapping[str, Any]] = {}
    for key, value in node.items():
        if isinstance(value, Mapping):
            nested[key] = value
        else:
            declarations[key] = str(value)
    parts: list[str] = []
    if declarations:
        parts.append(f"{selector} {{ {_format_declarations(declarations)} }}")
    for key in sorted(nested):
        nested_node = nested[key]
        if key.startswith("@"):
            lower = key.lower()
            if "keyframes" in lower:
                stops: list[str] = []
                for stop in sorted(nested_node):
                    frame = nested_node[stop]
                    if isinstance(frame, Mapping):
                        stop_decls = {k: str(v) for k, v in frame.items() if not isinstance(v, Mapping)}
                        if stop_decls:
                            stops.append(f"{stop} {{ {_format_declarations(stop_decls)} }}")
                if stops:
                    parts.append(f"{key} {{ {' '.join(stops)} }}")
            elif lower.startswith(("@font-face", "@property", "@page", "@counter-style")):
                direct = {k: str(v) for k, v in nested_node.items() if not isinstance(v, Mapping)}
                if direct:
                    parts.append(f"{key} {{ {_format_declarations(direct)} }}")
            else:
                inner = _render_style_node(selector, nested_node)
                if inner:
                    parts.append(f"{key} {{ {' '.join(inner)} }}")
        else:
            nested_selector = _resolve_nested_selector(selector, key)
            parts.extend(_render_style_node(nested_selector, nested_node))
    return parts


def _compile_class_rule(declarations: Mapping[str, Any]) -> CssClass:
    node = _canonical_style_node(declarations)
    if not node:
        return CssClass("")
    token = f"wc-{_hash_node(node)}"
    blocks = _render_style_node(f".{token}", node)
    return CssClass(token, rule_css=" ".join(blocks))


class _CssApi:
    """Callable ``css`` entry point exposing ``css.raw()``."""

    def __call__(self, declarations: Any = None, /, **kwargs: Any) -> CssClass:
        """Compile declarations into a deterministic ``CssClass``.

        Snake-case property names are normalized to kebab-case, custom
        properties starting with ``--`` are preserved verbatim, and keyword
        arguments override matching entries from ``declarations``.

        Args:
            declarations: Optional mapping of CSS property names to values.
            **kwargs: Additional CSS property declarations overriding the
                mapping.

        Returns:
            A deterministic ``CssClass`` token for the declarations, or an
            empty ``CssClass("")`` when no declarations are supplied.

        Raises:
            TypeError: If ``declarations`` is not a mapping, a key is not a
                string, or a declaration value is not a string, int, or float.
            ValueError: If a declaration property name is empty.

        """
        if declarations is not None and not isinstance(declarations, Mapping):
            raise TypeError(f"css() declarations must be a mapping or None (got {type(declarations).__name__})")
        merged: dict[str, Any] = {}
        if declarations is not None:
            for raw_key, raw_value in declarations.items():
                if not isinstance(raw_key, str):
                    raise TypeError(f"css() property keys must be str (got {type(raw_key).__name__})")
                merged[_normalize_property_name(raw_key)] = raw_value
        for raw_key, raw_value in kwargs.items():
            if not isinstance(raw_key, str):
                raise TypeError(f"css() property keys must be str (got {type(raw_key).__name__})")
            merged[_normalize_property_name(raw_key)] = raw_value
        if not merged:
            return CssClass("")
        flat: dict[str, str] = {}
        for prop, value in merged.items():
            if not prop:
                raise ValueError("css() property names must be non-empty strings")
            if isinstance(value, Mapping):
                raise TypeError(f"css() declaration for {prop!r} must be a scalar value, not a mapping")
            flat[prop] = _format_scalar(value, context=f"css() property {prop!r}")
        node = {key: flat[key] for key in sorted(flat)}
        token = f"wc-{_hash_node(node)}"
        rule_css = f".{token} {{ {_format_declarations(node)} }}"
        return CssClass(token, rule_css=rule_css)

    def raw(self, css_text: str) -> None:
        """Register raw CSS rules inside ``@layer app`` during the active render.

        Empty or whitespace-only text is ignored, calls outside an active
        ``RenderContext`` are no-ops, and duplicate blocks are emitted once.

        Args:
            css_text: Raw CSS source to register.

        Raises:
            TypeError: If ``css_text`` is not a string.

        """
        if not isinstance(css_text, str):
            raise TypeError(f"css.raw() expects str (got {type(css_text).__name__})")
        if not css_text.strip():
            return
        from webcompy.css._collector import _get_active_collector

        collector = _get_active_collector()
        if collector is not None:
            collector.collect_raw(css_text.strip())
        return None


css = _CssApi()
"""Callable CSS authoring entry point with a ``raw()`` method for raw blocks."""

__all__ = ["css"]
