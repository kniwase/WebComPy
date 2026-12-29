"""Headless Stat component rendering a KPI label, value, delta, and sparkline."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue, switch
from webcompy.elements.raw import create_element
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Stat", "StatProps"]


class StatProps(TypedDict, total=False):
    """Props accepted by the headless ``Stat`` component."""

    label: str | SignalBase[Any]
    value: str | int | float | SignalBase[Any]
    delta: int | float | SignalBase[Any]
    delta_label: str | SignalBase[Any]
    inverse: bool | SignalBase[bool]
    sparkline: Sequence[int | float] | SignalBase[Any]
    cls: ClassValue
    cls_label: ClassValue
    cls_value: ClassValue
    cls_delta: ClassValue
    cls_sparkline: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-stat"
_LABEL_CLASS = "webcompy-headless-stat-label"
_VALUE_CLASS = "webcompy-headless-stat-value"
_DELTA_CLASS = "webcompy-headless-stat-delta"
_SPARKLINE_CLASS = "webcompy-headless-stat-sparkline"


def _unwrap(raw: Any, default: Any = None) -> Any:
    """Return the current value of ``raw``, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` to read.
        default: Value returned when the unwrapped value is ``None``.

    Returns:
        The unwrapped value, or ``default`` when it is ``None``.

    """
    value = raw.value if isinstance(raw, SignalBase) else raw
    return default if value is None else value


def _fmt_value(value: Any) -> str:
    """Format a KPI value for display.

    Args:
        value: Value to format.

    Returns:
        The display string; integral floats lose their decimal part.

    """
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return str(int(value))
        return repr(value)
    return str(value)


def _read_text(raw: Any, default: str = "") -> str:
    """Read a display prop as text.

    Args:
        raw: Plain value or ``SignalBase`` holding the text.
        default: Text used when the unwrapped value is ``None``.

    Returns:
        The formatted text.

    """
    value = _unwrap(raw, None)
    if value is None:
        return default
    return _fmt_value(value)


def _read_float(raw: Any) -> float | None:
    """Read a numeric prop as a finite float.

    Args:
        raw: Plain value or ``SignalBase`` holding the number.

    Returns:
        The finite float, or ``None`` when missing or non-finite.

    """
    value = _unwrap(raw, None)
    if value is None:
        return None
    try:
        result = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _trend_for(delta: float | None, inverse: bool) -> str:
    """Compute the ``data-trend`` polarity for a delta.

    Args:
        delta: Finite delta value, or ``None`` when unavailable.
        inverse: Whether to invert non-zero polarity.

    Returns:
        ``"positive"``, ``"negative"``, or ``"neutral"`` for zero and
        unavailable deltas.

    """
    if delta is None or delta == 0:
        return "neutral"
    positive = delta > 0
    if inverse:
        positive = not positive
    return "positive" if positive else "negative"


def _fmt_coord(value: float) -> str:
    """Format one SVG coordinate with at most two decimal places.

    Args:
        value: Coordinate in the ``0`` to ``100`` range.

    Returns:
        The trimmed coordinate string.

    """
    rounded = round(float(value), 2)
    if rounded == int(rounded):
        return str(int(rounded))
    return f"{rounded:.2f}".rstrip("0").rstrip(".")


def _sparkline_points(series: Any) -> str | None:
    """Build normalized SVG polyline points for a sparkline series.

    Args:
        series: Iterable of numeric samples, or ``None``.

    Returns:
        Space-separated ``"x,y"`` points normalized to ``[0, 100]`` on
        both axes (constant and single-point series use the ``y=50``
        midline), or ``None`` when no finite sample remains.

    """
    if series is None:
        return None
    values: list[float] = []
    try:
        iterator = iter(series)
    except TypeError:
        return None
    for item in iterator:
        try:
            number = float(item)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            values.append(number)
    if not values:
        return None
    if len(values) == 1:
        return "50,50"
    low = min(values)
    high = max(values)
    coords: list[str] = []
    for index, value in enumerate(values):
        x_coord = index * 100 / (len(values) - 1)
        y_coord = 50.0 if high == low else 100.0 - (value - low) / (high - low) * 100.0
        coords.append(f"{_fmt_coord(x_coord)},{_fmt_coord(y_coord)}")
    return " ".join(coords)


@define_component(custom_element_name="headless-stat")
def Stat(context: ComponentContext[StatProps]) -> Any:
    """Render a KPI metric with an optional delta badge and sparkline.

    A zero ``delta`` renders with neutral trend polarity, ``inverse``
    inverts the polarity of non-zero deltas, and the ``sparkline``
    series renders as a pure-SVG polyline normalized to ``[0, 100]``
    (omitted entirely when empty, including when a signal series
    later becomes empty, with constant series on the ``y=50``
    midline). A missing ``delta`` omits the trend badge.
    Non-finite numeric samples are dropped from the sparkline and a
    non-finite delta renders with neutral polarity. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the stat props plus the
            ``cls``, ``cls_label``, ``cls_value``, ``cls_delta``, and
            ``cls_sparkline`` props.

    Returns:
        The rendered headless stat element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)

    label_raw = props.get("label", "")
    value_raw = props.get("value", "")
    delta_raw = props.get("delta")
    delta_label_raw = props.get("delta_label")
    inverse_raw = props.get("inverse", False)
    sparkline_raw = props.get("sparkline")

    def _inverse() -> bool:
        """Return the effective inverse flag."""
        return bool(_unwrap(inverse_raw, False))

    def _delta_text() -> str:
        """Compose the delta badge text from value and label."""
        delta = _read_float(delta_raw)
        parts: list[str] = []
        if delta is not None:
            parts.append(_fmt_value(delta))
        label = _read_text(delta_label_raw)
        if label:
            parts.append(label)
        return " ".join(parts)

    children: list[Any] = [
        create_element(
            "span",
            {"class": cls_attr(_LABEL_CLASS, props.get("cls_label", None))},
            use_computed(lambda: _read_text(label_raw)),
        ),
        create_element(
            "span",
            {"class": cls_attr(_VALUE_CLASS, props.get("cls_value", None))},
            use_computed(lambda: _read_text(value_raw)),
        ),
    ]

    if isinstance(delta_raw, SignalBase):
        has_delta = use_computed(lambda: _read_float(delta_raw) is not None or bool(_read_text(delta_label_raw)))

        def _make_delta() -> Any:
            """Build the delta badge for the current signal value."""
            delta_attrs: dict[str, Any] = {
                "class": cls_attr(_DELTA_CLASS, props.get("cls_delta", None)),
                "data-trend": use_computed(lambda: _trend_for(_read_float(delta_raw), _inverse())),
            }
            return create_element("span", delta_attrs, use_computed(_delta_text))

        children.append(switch({"case": has_delta, "generator": _make_delta}))
    elif delta_raw is not None:
        delta_attrs = {
            "class": cls_attr(_DELTA_CLASS, props.get("cls_delta", None)),
            "data-trend": use_computed(lambda: _trend_for(_read_float(delta_raw), _inverse())),
        }
        children.append(create_element("span", delta_attrs, use_computed(_delta_text)))

    sparkline_is_signal = isinstance(sparkline_raw, SignalBase)
    initial_points = _sparkline_points(_unwrap(sparkline_raw, None))
    if sparkline_is_signal:
        points_attr: Any = use_computed(lambda: _sparkline_points(_unwrap(sparkline_raw, None)) or "")
        has_points = use_computed(lambda: bool(points_attr.value))

        def _make_sparkline() -> Any:
            """Build the sparkline SVG for the current signal series."""
            svg_attrs: dict[str, Any] = {
                "aria-hidden": "true",
                "viewBox": "0 0 100 100",
                "preserveAspectRatio": "none",
                "class": cls_attr(_SPARKLINE_CLASS, props.get("cls_sparkline", None)),
            }
            polyline = create_element(cast("Any", "polyline"), {"fill": "none", "points": points_attr})
            return create_element("svg", svg_attrs, polyline)

        children.append(switch({"case": has_points, "generator": _make_sparkline}))
    elif initial_points is not None:
        svg_attrs = {
            "aria-hidden": "true",
            "viewBox": "0 0 100 100",
            "preserveAspectRatio": "none",
            "class": cls_attr(_SPARKLINE_CLASS, props.get("cls_sparkline", None)),
        }
        polyline = create_element(cast("Any", "polyline"), {"fill": "none", "points": initial_points})
        children.append(create_element("svg", svg_attrs, polyline))

    return create_element(
        "div",
        {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        *children,
    )
