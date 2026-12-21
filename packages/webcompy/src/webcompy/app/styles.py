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

import json
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Literal, TypeAlias, cast

from webcompy.components._component import _active_app_context
from webcompy.di import inject
from webcompy.di._keys import _PRE_PAINT_SIGNALS_KEY
from webcompy.ports._keys import COOKIE_PORT_KEY, DOM_PORT_KEY, STORAGE_PORT_KEY
from webcompy.ports._storage import StorageArea
from webcompy.signal import Computed, Signal, SignalBase
from webcompy.utils import IS_BROWSER_MAIN

if TYPE_CHECKING:
    from webcompy.signal._base import CallbackConsumerNode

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


def _match_pre_paint_variant(spec: PrePaintStyle, raw: str | None) -> str | None:
    if raw is None:
        return None
    if raw in spec.variants:
        return raw
    if spec.case_insensitive:
        lowered = raw.lower()
        for variant_name in spec.variants:
            if variant_name.lower() == lowered:
                return variant_name
    return None


def _local_storage() -> Any:
    if not IS_BROWSER_MAIN:
        return None
    import js  # type: ignore[import-not-found]

    return js.window.localStorage


def _session_storage() -> Any:
    if not IS_BROWSER_MAIN:
        return None
    import js  # type: ignore[import-not-found]

    return js.window.sessionStorage


def _is_storage_missing(raw: Any) -> bool:
    if raw is None:
        return True
    if IS_BROWSER_MAIN:
        from webcompy.ports._browser._raw import is_js_none

        return is_js_none(raw)
    return False


def _read_pre_paint_storage_value(spec: PrePaintStyle) -> str | None:
    if spec.storage == "cookie":
        cookie_port = inject(COOKIE_PORT_KEY, default=None)
        raw = cookie_port.get(spec.key) if cookie_port is not None else None
        return _match_pre_paint_variant(spec, raw)

    area: StorageArea = "local" if spec.storage == "local_storage" else "session"
    storage_port = inject(STORAGE_PORT_KEY, default=None)
    raw_str: str | None = None
    if storage_port is not None:
        if storage_port.noop:
            return None
        try:
            raw_str = storage_port.get_item(area, spec.key)
        except Exception:
            return None
    else:
        try:
            storage_obj = _local_storage() if spec.storage == "local_storage" else _session_storage()
            if storage_obj is None:
                return None
            raw_val = storage_obj.getItem(spec.key)
        except Exception:
            return None
        if _is_storage_missing(raw_val):
            return None
        raw_str = str(raw_val)

    if raw_str is None:
        return None
    matched = _match_pre_paint_variant(spec, raw_str)
    if matched is not None:
        return matched
    try:
        decoded = json.loads(raw_str)
    except (ValueError, TypeError):
        return None
    if isinstance(decoded, str):
        return _match_pre_paint_variant(spec, decoded)
    return None


def _resolve_pre_paint_initial_variant(spec: PrePaintStyle) -> str:
    matched = _read_pre_paint_storage_value(spec)
    return matched if matched is not None else spec.default


def _write_pre_paint_storage_value(
    spec: PrePaintStyle,
    value: str,
    cookie_port: Any = None,
    storage_port: Any = None,
) -> None:
    if spec.storage == "cookie":
        port = cookie_port if cookie_port is not None else inject(COOKIE_PORT_KEY, default=None)
        if port is not None:
            port.set(
                spec.key,
                value,
                max_age=spec.cookie_max_age,
                path="/",
                samesite=spec.cookie_samesite,
            )
        return

    area: StorageArea = "local" if spec.storage == "local_storage" else "session"
    s_port = storage_port if storage_port is not None else inject(STORAGE_PORT_KEY, default=None)
    if s_port is not None:
        if s_port.noop:
            return
        try:
            s_port.set_item(area, spec.key, json.dumps(value))
        except Exception:
            logging.warning(f"webcompy pre-paint style: failed to write key {spec.key!r}")
        return

    try:
        storage_obj = _local_storage() if spec.storage == "local_storage" else _session_storage()
        if storage_obj is None:
            return
        storage_obj.setItem(spec.key, json.dumps(value))
    except Exception:
        logging.warning(f"webcompy pre-paint style: failed to write key {spec.key!r}")


def _resolve_pre_paint_css(spec: PrePaintStyle, variant: str) -> str:
    matched = _match_pre_paint_variant(spec, variant)
    return spec.variants[matched if matched is not None else spec.default]


def _register_pre_paint_style(
    spec: PrePaintStyle,
    idx: int,
) -> tuple[Computed[str], str, CallbackConsumerNode | None]:
    ctx = _active_app_context.get()
    registry = inject(_PRE_PAINT_SIGNALS_KEY, default=None)
    cookie_port = inject(COOKIE_PORT_KEY, default=None)
    storage_port = inject(STORAGE_PORT_KEY, default=None)
    stored_variant = _resolve_pre_paint_initial_variant(spec)

    hydrating = bool(
        ctx is not None
        and (
            getattr(ctx, "_hydration_in_progress", False)
            or (
                getattr(getattr(ctx, "_app", None), "_hydrate", False)
                and not getattr(ctx, "_hydration_payload_closed", True)
            )
        )
    )
    ssr_variant = stored_variant
    initial_variant = stored_variant
    hydrated_style_found = False

    if hydrating:
        dom_port = inject(DOM_PORT_KEY, default=None)
        if dom_port is not None:
            style_el = dom_port.query_selector(f'style[data-webcompy-dynamic="{idx}"]')
            if style_el is not None:
                hydrated_style_found = True
                raw_ssr = style_el.getAttribute("data-webcompy-ssr-variant")
                matched_ssr = _match_pre_paint_variant(spec, str(raw_ssr)) if raw_ssr is not None else None
                ssr_variant = matched_ssr if matched_ssr is not None else spec.default
                initial_variant = ssr_variant

    variant_signal = Signal(initial_variant)
    if registry is not None:
        registry[spec] = variant_signal

    suppress_persist = [False]
    if hydrated_style_found and ctx is not None and ssr_variant != stored_variant:

        def _sync_after_hydration() -> None:
            suppress_persist[0] = True
            try:
                variant_signal.set_value(stored_variant)
            finally:
                suppress_persist[0] = False

        ctx._add_post_hydration_callback(_sync_after_hydration)

    def _on_variant_change(new_value: str) -> None:
        if suppress_persist[0]:
            return
        if not isinstance(new_value, str):
            logging.warning(
                f"webcompy pre-paint style: expected str variant for key {spec.key!r}, got {type(new_value).__name__}"
            )
            return
        matched = _match_pre_paint_variant(spec, new_value)
        if matched is None:
            logging.warning(
                f"webcompy pre-paint style: unknown variant {new_value!r} for key {spec.key!r}; ignoring storage write"
            )
            return
        _write_pre_paint_storage_value(
            spec,
            matched,
            cookie_port=cookie_port,
            storage_port=storage_port,
        )

    write_consumer = variant_signal.on_after_updating(_on_variant_change)
    computed_css = Computed(lambda: _resolve_pre_paint_css(spec, variant_signal.value))
    return computed_css, ssr_variant, write_consumer


def _build_pre_paint_manifest_json(bindings: dict[int, tuple[PrePaintStyle, str]]) -> str:
    entries = [
        {
            "i": idx,
            "k": spec.key,
            "s": spec.storage,
            "ci": spec.case_insensitive,
            "v": list(spec.variants.items()),
        }
        for idx, (spec, _ssr_variant) in sorted(bindings.items(), key=lambda item: item[0])
    ]
    return json.dumps(entries, separators=(",", ":")).replace("</", "<\\/").replace("<!--", "\\u003c!--")


def _build_pre_paint_runner_js(bindings: dict[int, tuple[PrePaintStyle, str]]) -> str:
    payload_json = _build_pre_paint_manifest_json(bindings)
    return (
        "(()=>{"
        f"var b={payload_json};"
        "var cm=null;"
        "function rc(k){"
        'if(cm===null){cm=new Map();var c=document.cookie?document.cookie.split(";"):[];'
        'for(var i=0;i<c.length;i++){var s=c[i].trim();if(!s)continue;var e=s.indexOf("=");'
        "if(e<0)continue;var n=s.slice(0,e);var v=s.slice(e+1);"
        "try{n=decodeURIComponent(n)}catch(_){}try{v=decodeURIComponent(v)}catch(_){}"
        "if(!cm.has(n))cm.set(n,v);}}"
        "return cm.has(k)?cm.get(k):null;"
        "}"
        "function mv(e,raw){"
        'if(typeof raw!=="string")return null;'
        'var lw=e.ci?raw.toLowerCase():"";'
        "var vs=e.v;"
        "for(var j=0;j<vs.length;j++){"
        "var k=vs[j][0];"
        "if(k===raw||(e.ci&&k.toLowerCase()===lw))return vs[j][1];"
        "}"
        "return null;"
        "}"
        "for(var i=0;i<b.length;i++){"
        "var e=b[i];var raw=null;"
        "try{"
        'if(e.s==="cookie"){raw=rc(e.k);}'
        'else{var st=e.s==="local_storage"?window.localStorage:window.sessionStorage;'
        "var v=st?st.getItem(e.k):null;"
        'if(v!==null){if(mv(e,v)!==null){raw=v;}else{try{var p=JSON.parse(v);if(typeof p==="string")raw=p;}catch(_){raw=v;}}}}'
        "}catch(_){}"
        "var css=mv(e,raw);"
        "if(css!==null){"
        """var el=document.querySelector('style[data-webcompy-dynamic="'+e.i+'"]');"""
        "if(el&&el.textContent!==css)el.textContent=css;"
        "}"
        "}"
        "})();"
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
    registry = inject(_PRE_PAINT_SIGNALS_KEY, default=None)
    if registry is None or spec not in registry:
        raise LookupError(
            f"PrePaintStyle {spec.key!r} is not registered in the active render context. "
            "Register it via app.append_style(spec) before calling use_pre_paint_style()."
        )
    return cast("Signal[str]", registry[spec])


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
