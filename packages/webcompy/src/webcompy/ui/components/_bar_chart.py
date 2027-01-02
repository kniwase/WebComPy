"""Themed BarChart component rendering a responsive SVG bar chart with token styling."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props
from webcompy.ui.headless._bar_chart import BarChart as HeadlessBarChart

__all__ = ["BarChart", "BarChartProps", "ThemedBarChartProps"]


class ThemedBarChartProps(TypedDict, total=False):
    """Props accepted by the themed ``BarChart`` component."""

    data: Any
    x: str | None
    y: str | Sequence[str] | None
    max_rows: int | None
    title: str | None
    aria_label: str | None
    legend: bool | None
    cls: ClassValue
    cls_svg: ClassValue
    cls_legend: ClassValue
    cls_tooltip: ClassValue


BarChartProps = ThemedBarChartProps

_CHART_PREFIX = "webcompy-bar-chart"
_FORWARDED_KEYS = (
    "data",
    "x",
    "y",
    "max_rows",
    "title",
    "aria_label",
    "legend",
    "cls",
    "cls_svg",
    "cls_legend",
    "cls_tooltip",
)


@define_component(custom_element_name="webcompy-bar-chart")
def BarChart(context: ComponentContext[ThemedBarChartProps]) -> Any:
    """Render a themed responsive SVG bar chart.

    Composes the headless ``BarChart`` with the default
    ``webcompy-bar-chart`` classes whose token-based rules live in the
    shipped primitives stylesheet, mapping wrapped series indices to
    chart color tokens; user classes are appended after the themed
    defaults. Row normalization, categorical slots, zero-anchored
    domains, and query state precedence follow the headless component
    contract. Legacy ``class_name``/``class_*`` props raise
    ``TypeError``.

    Args:
        context: Component context carrying the chart data props plus
            the ``title``, ``aria_label``, ``legend``, ``cls``,
            ``cls_svg``, ``cls_legend``, and ``cls_tooltip`` props.

    Returns:
        The rendered themed bar chart element.

    """
    props: dict[str, Any] = dict(context.props or {})
    reject_legacy_class_props(props)
    headless_props: dict[str, Any] = {"_chart_prefix": _CHART_PREFIX}
    for key in _FORWARDED_KEYS:
        if key in props:
            headless_props[key] = props[key]
    return HeadlessBarChart(cast("Any", headless_props))
