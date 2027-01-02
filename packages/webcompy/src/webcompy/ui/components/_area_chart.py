"""Themed AreaChart component rendering a responsive SVG area chart with token styling."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui._class_utils import reject_legacy_class_props
from webcompy.ui.headless._area_chart import AreaChart as HeadlessAreaChart

__all__ = ["AreaChart", "AreaChartProps", "ThemedAreaChartProps"]


class ThemedAreaChartProps(TypedDict, total=False):
    """Props accepted by the themed ``AreaChart`` component."""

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


AreaChartProps = ThemedAreaChartProps

_CHART_PREFIX = "webcompy-area-chart"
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


@define_component(custom_element_name="webcompy-area-chart")
def AreaChart(context: ComponentContext[ThemedAreaChartProps]) -> Any:
    """Render a themed responsive SVG area chart.

    Composes the headless ``AreaChart`` with the default
    ``webcompy-area-chart`` classes whose token-based rules live in the
    shipped primitives stylesheet, mapping wrapped series indices to
    chart color tokens on fill and stroke paths; user classes are
    appended after the themed defaults. Row normalization,
    zero-anchored domains, and query state precedence follow the
    headless component contract. Legacy ``class_name``/``class_*``
    props raise ``TypeError``.

    Args:
        context: Component context carrying the chart data props plus
            the ``title``, ``aria_label``, ``legend``, ``cls``,
            ``cls_svg``, ``cls_legend``, and ``cls_tooltip`` props.

    Returns:
        The rendered themed area chart element.

    """
    props: dict[str, Any] = dict(context.props or {})
    reject_legacy_class_props(props)
    headless_props: dict[str, Any] = {"_chart_prefix": _CHART_PREFIX}
    for key in _FORWARDED_KEYS:
        if key in props:
            headless_props[key] = props[key]
    return HeadlessAreaChart(cast("Any", headless_props))
