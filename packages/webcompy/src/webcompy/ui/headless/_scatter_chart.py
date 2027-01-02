"""Headless ScatterChart component rendering a responsive SVG scatter chart."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.ui.headless._chart_utils import build_chart

__all__ = ["ScatterChart", "ScatterChartProps"]


class ScatterChartProps(TypedDict, total=False):
    """Props accepted by the headless ``ScatterChart`` component."""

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


@define_component(custom_element_name="headless-scatter-chart")
def ScatterChart(context: ComponentContext[ScatterChartProps]) -> Any:
    """Render a responsive SVG scatter chart.

    ``data`` accepts row mappings, dataclass instances, ``to_dict``
    objects, duck-typed scientific tabular objects (without importing
    optional libraries), a signal holding rows, a reactive query result,
    or ``None``; optional ``max_rows`` caps materialized rows (``None``
    means unlimited); invalid shapes and invalid ``x``/``y`` prop types
    raise ``TypeError`` or ``ValueError``. Explicit ``x`` values use a linear numeric scale
    only, omitting points with non-numeric or non-finite coordinates;
    with omitted ``x`` and ``y``, two or more numeric columns infer the
    first as ``x`` and the rest as series. Query error and loading
    states take precedence over empty and ready rendering, serve only
    an HTML status region (with a scheduling Retry action in the error
    state), and defer data validation until both clear. Ready charts
    render focusable circles with wrapped ``data-series-index`` values
    and no color styling attributes. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the chart data props plus
            the ``title``, ``aria_label``, ``legend``, ``cls``,
            ``cls_svg``, ``cls_legend``, and ``cls_tooltip`` props.

    Returns:
        The rendered headless scatter chart element.

    """
    return build_chart(
        "scatter",
        context.props or {},
        default_prefix="webcompy-headless-scatter-chart",
        fallback_label="Scatter chart",
        context=context,
    )
