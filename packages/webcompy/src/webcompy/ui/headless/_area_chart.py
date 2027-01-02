"""Headless AreaChart component rendering a responsive SVG area chart."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui.headless._chart_utils import build_chart

__all__ = ["AreaChart", "AreaChartProps"]


class AreaChartProps(TypedDict, total=False):
    """Props accepted by the headless ``AreaChart`` component."""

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


@define_component(custom_element_name="headless-area-chart")
def AreaChart(context: ComponentContext[AreaChartProps]) -> Any:
    """Render a responsive SVG area chart.

    ``data`` accepts row mappings, dataclass instances, ``to_dict``
    objects, duck-typed scientific tabular objects (without importing
    optional libraries), a signal holding rows, a reactive query result,
    or ``None``; optional ``max_rows`` caps materialized rows (``None``
    means unlimited); invalid shapes and invalid ``x``/``y`` prop types
    raise ``TypeError`` or ``ValueError``. The finite ``y`` domain anchors at zero and each
    contiguous finite run renders a filled path anchored at the zero
    baseline plus a matching stroke path and focusable circle markers.
    Query error and loading states take precedence over empty and ready
    rendering, serve only an HTML status region (with a scheduling
    Retry action in the error state), and defer data validation until
    both clear. Ready charts use wrapped ``data-series-index`` values
    with no color styling attributes. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the chart data props plus
            the ``title``, ``aria_label``, ``legend``, ``cls``,
            ``cls_svg``, ``cls_legend``, and ``cls_tooltip`` props.

    Returns:
        The rendered headless area chart element.

    """
    return build_chart(
        "area",
        context.props or {},
        default_prefix="webcompy-headless-area-chart",
        fallback_label="Area chart",
        context=context,
    )
