"""Headless Math component rendering LaTeX expressions as MathML Core."""

from __future__ import annotations

import contextlib
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements import ClassValue, repeat
from webcompy.elements.raw import create_element
from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._element import Element
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.signal._computed import _claim_owned_computed
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.math import MATH_RENDERER_KEY
from webcompy.ui.math._compiler import compile_latex_to_mathml

__all__ = ["Math", "MathProps"]


class MathProps(TypedDict, total=False):
    """Props accepted by the headless ``Math`` component."""

    latex: str | SignalBase[str]
    display: bool | SignalBase[bool]
    cls: ClassValue
    cls_fallback: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-math"
_FALLBACK_CLASS = "webcompy-headless-math-fallback"


def _read_str(raw: Any) -> str:
    """Read a text prop as a string.

    Args:
        raw: Plain value or ``SignalBase`` holding the text.

    Returns:
        The text value, or an empty string when missing.

    """
    value = raw.value if isinstance(raw, SignalBase) else raw
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


def _read_bool(raw: Any) -> bool:
    """Read a boolean prop.

    Args:
        raw: Plain value or ``SignalBase`` holding the boolean.

    Returns:
        The boolean value.

    """
    if isinstance(raw, SignalBase):
        return bool(raw.value)
    return bool(raw)


def _render_content(renderer: Any, latex_str: str, display_bool: bool) -> tuple[ElementAbstract, bool]:
    """Render LaTeX through a DI renderer or the built-in compiler.

    Args:
        renderer: Optional DI ``MathRenderer`` override.
        latex_str: LaTeX source to render.
        display_bool: Whether to render as block-level display math.

    Returns:
        The rendered element and whether it is a fallback.

    Raises:
        TypeError: If a DI renderer returns a non-element value.

    """
    if renderer is not None:
        rendered = renderer.render(latex_str, display=display_bool)
        if not isinstance(rendered, ElementAbstract):
            raise TypeError(f"MathRenderer.render must return an ElementAbstract, got {type(rendered).__name__}")
        return rendered, False
    return compile_latex_to_mathml(latex_str, display=display_bool)


def _compiler_is_fallback(renderer: Any, latex_str: str, display_bool: bool) -> bool:
    """Report whether the built-in compiler falls back for an expression.

    Args:
        renderer: Optional DI ``MathRenderer`` override.
        latex_str: LaTeX source to check.
        display_bool: Whether to render as block-level display math.

    Returns:
        Whether compilation would use the escaped text fallback.

    """
    if renderer is not None:
        return False
    return compile_latex_to_mathml(latex_str, display=display_bool)[1]


@define_component(custom_element_name="headless-math")
def Math(context: ComponentContext[MathProps]) -> Any:
    """Render a LaTeX expression as MathML Core.

    The expression is converted to native MathML Core in pure Python,
    or delegated to a ``MathRenderer`` provided through the DI
    ``MATH_RENDERER_KEY`` when one is present in scope. Malformed,
    deeply nested, or unsafe expressions fall back to strictly escaped
    source text inside a fallback wrapper. The root element carries
    ``data-display`` and ``data-state`` attributes, and signal-backed
    ``latex`` or ``display`` props re-render on change. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the ``latex``, ``display``,
            ``cls``, and ``cls_fallback`` props.

    Returns:
        The rendered headless math element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    latex_raw = props.get("latex", "")
    display_raw = props.get("display", False)
    renderer = inject(MATH_RENDERER_KEY, default=None)

    def _wrap(rendered: ElementAbstract, is_fallback: bool) -> Any:
        """Wrap a rendered or fallback element for display.

        Args:
            rendered: Compiled or DI-rendered element.
            is_fallback: Whether rendering used the escaped fallback.

        Returns:
            The fallback wrapper, the classed math element, or the
            rendered element unchanged.

        """
        if is_fallback:
            return create_element(
                "span",
                {"class": cls_attr(_FALLBACK_CLASS, props.get("cls_fallback", None))},
                rendered,
            )
        if isinstance(rendered, Element) and getattr(rendered, "_tag_name", None) == "math":
            math_cls = cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))
            rendered._attrs["class"] = math_cls
            _claim_owned_computed(rendered, "__attr_class", math_cls)
        return rendered

    def _build(latex_str: str, display_bool: bool) -> Any:
        """Render and wrap one expression.

        Args:
            latex_str: LaTeX source to render.
            display_bool: Whether to render as block-level display math.

        Returns:
            The wrapped rendered element.

        """
        rendered, is_fallback = _render_content(renderer, latex_str, display_bool)
        return _wrap(rendered, is_fallback)

    is_reactive = isinstance(latex_raw, SignalBase) or isinstance(display_raw, SignalBase)
    if not is_reactive:
        display_bool = _read_bool(display_raw)
        rendered, is_fallback = _render_content(renderer, _read_str(latex_raw), display_bool)
        root_attrs: dict[str, Any] = {
            "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
            "data-display": "block" if display_bool else "inline",
            "data-state": "fallback" if is_fallback else "rendered",
        }
        return create_element("span", root_attrs, _wrap(rendered, is_fallback))

    version_state = use_state("math-version", lambda: 0)
    version_counter = [0]
    consumers: list[Any] = []

    def _bump(_value: Any = None) -> None:
        """Advance the monotonic render version.

        Args:
            _value: New value reported by the observed prop signal.

        """
        version_counter[0] += 1
        version_state.value = version_counter[0]

    if isinstance(latex_raw, SignalBase):
        consumers.append(latex_raw.on_after_updating(_bump))
    if isinstance(display_raw, SignalBase):
        consumers.append(display_raw.on_after_updating(_bump))

    versions = use_computed(lambda: [version_state.value])
    data_display = use_computed(lambda: "block" if _read_bool(display_raw) else "inline")
    data_state = use_computed(
        lambda: (
            "fallback" if _compiler_is_fallback(renderer, _read_str(latex_raw), _read_bool(display_raw)) else "rendered"
        )
    )

    def _on_destroy() -> None:
        """Destroy signal observers and computeds owned by this component."""
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)
        for computed in (versions, data_display, data_state):
            with contextlib.suppress(Exception):
                consumer_destroy(computed)

    _register_before_destroy_chained(_on_destroy)

    def _make_content(version: int, _key: Any = None) -> Any:
        """Build the math content for one render version.

        Args:
            version: Monotonic render version supplied by ``repeat``.
            _key: Repeat key supplied alongside the version.

        Returns:
            The wrapped rendered element for the current props.

        """
        del version
        return _build(_read_str(latex_raw), _read_bool(display_raw))

    reactive_attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "data-display": data_display,
        "data-state": data_state,
    }
    return create_element(
        "span",
        reactive_attrs,
        repeat(versions, _make_content, key=lambda version: version),
    )
