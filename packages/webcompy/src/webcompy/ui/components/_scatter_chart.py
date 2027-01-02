"""Themed ScatterChart component rendering a responsive SVG scatter chart with token styling."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props
from webcompy.ui.headless._scatter_chart import ScatterChart as HeadlessScatterChart

__all__ = ["ScatterChart", "ScatterChartProps", "ThemedScatterChartProps"]


class ThemedScatterChartProps(TypedDict, total=False):
    """Props accepted by the themed ``ScatterChart`` component."""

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


ScatterChartProps = ThemedScatterChartProps

_CHART_PREFIX = "webcompy-scatter-chart"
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


@define_component(custom_element_name="webcompy-scatter-chart")
def ScatterChart(context: ComponentContext[ThemedScatterChartProps]) -> Any:
    """Render a themed responsive SVG scatter chart.

    Composes the headless ``ScatterChart`` with the default
    ``webcompy-scatter-chart`` classes whose token-based rules live in
    the shipped primitives stylesheet, mapping wrapped series indices
    to chart color tokens; user classes are appended after the themed
    defaults. Row normalization, numeric-only explicit ``x`` handling,
    column inference, and query state precedence follow the headless
    component contract. Legacy ``class_name``/``class_*`` props raise
    ``TypeError``.

    Args:
        context: Component context carrying the chart data props plus
            the ``title``, ``aria_label``, ``legend``, ``cls``,
            ``cls_svg``, ``cls_legend``, and ``cls_tooltip`` props.

    Returns:
        The rendered themed scatter chart element.

    """
    props: dict[str, Any] = dict(context.props or {})
    reject_legacy_class_props(props)
    headless_props: dict[str, Any] = {"_chart_prefix": _CHART_PREFIX}
    for key in _FORWARDED_KEYS:
        if key in props:
            headless_props[key] = props[key]
    return HeadlessScatterChart(cast("Any", headless_props))
