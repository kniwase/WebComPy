"""Shared pure-Python helpers for the SVG chart components."""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import inspect
import math
import sys
import warnings
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any

from webcompy.aio._aio import _aio_run_task
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements import repeat, switch
from webcompy.elements.raw import create_element, event
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY
from webcompy.signal import Computed, Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._dom_id import component_dom_id

if TYPE_CHECKING:
    from webcompy.data import QueryResult

__all__ = ["build_chart"]

_VIEW_WIDTH = 640.0
_VIEW_HEIGHT = 360.0
_PLOT_LEFT = 52.0
_PLOT_RIGHT = 616.0
_PLOT_TOP = 20.0
_PLOT_BOTTOM = 328.0
_QUERY_SIGNAL_ATTRS = ("data", "error", "state", "is_loading", "is_fetching", "is_stale")


def _fmt_coord(value: float) -> str:
    """Format one SVG coordinate with at most two decimal places.

    Args:
        value: Coordinate value to format.

    Returns:
        The trimmed coordinate string.

    """
    rounded = round(float(value), 2)
    if rounded == int(rounded):
        return str(int(rounded))
    return f"{rounded:.2f}".rstrip("0").rstrip(".")


def _fmt_number(value: Any) -> str:
    """Format a raw cell value for labels and accessible text.

    Args:
        value: Raw cell value.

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


def _finite_float(value: Any) -> float | None:
    """Return ``value`` as a finite float, or ``None`` when not finite numeric.

    ``bool`` values, non-numeric values, ``NaN``/infinities, and huge
    integers that cannot convert to ``float`` (raising ``OverflowError``)
    are all treated as non-finite.

    Args:
        value: Raw cell value.

    Returns:
        The finite float value, or ``None``.

    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return float(value) if math.isfinite(value) else None
    except OverflowError:
        return None


def _is_nonfinite_numeric(value: Any) -> bool:
    """Return whether ``value`` is a non-finite numeric cell.

    Args:
        value: Raw cell value.

    Returns:
        ``True`` for ``NaN``/infinite/unconvertible numeric values,
        ``False`` otherwise.

    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return _finite_float(value) is None


def _validate_axis_props(x_prop: Any, y_prop: Any) -> None:
    """Validate the ``x`` and ``y`` props, raising ``TypeError``.

    Args:
        x_prop: The ``x`` prop value.
        y_prop: The ``y`` prop value.

    Raises:
        TypeError: When ``x`` is neither ``None`` nor ``str``, or ``y`` is
            neither ``None``, a ``str``, nor a non-bytes sequence of strings.

    """
    if x_prop is not None and not isinstance(x_prop, str):
        raise TypeError(f"x must be a string column name or None, got {type(x_prop).__name__}")
    if y_prop is None or isinstance(y_prop, str):
        return
    if isinstance(y_prop, (bytes, bytearray, memoryview)) or not isinstance(y_prop, Sequence):
        raise TypeError(f"y must be a string, a sequence of strings, or None, got {type(y_prop).__name__}")
    for item in y_prop:
        if not isinstance(item, str):
            raise TypeError(f"y entries must be strings, got {type(item).__name__}")


def _normalize_row(row: Any) -> dict[str, Any]:
    """Normalize one row into a plain mapping using shallow extraction.

    Mappings become ``dict(row)``; dataclass instances contribute their
    fields by reference via ``dataclasses.fields``; objects with a callable
    ``to_dict`` method contribute ``dict(row.to_dict())``.

    Args:
        row: Mapping, dataclass instance, or ``to_dict`` object.

    Returns:
        The row as a plain ``dict`` sharing nested values by reference.

    Raises:
        TypeError: When the row has none of the supported shapes.

    """
    if isinstance(row, Mapping):
        return dict(row)
    if dataclasses.is_dataclass(row) and not isinstance(row, type):
        return {field_info.name: getattr(row, field_info.name) for field_info in dataclasses.fields(row)}
    to_dict = getattr(row, "to_dict", None)
    if callable(to_dict):
        result = to_dict()
        if isinstance(result, Mapping):
            return dict(result)
        raise TypeError(f"to_dict() must return a mapping, got {type(result).__name__}")
    raise TypeError(f"unsupported row type {type(row).__name__}; expected mapping, dataclass, or to_dict object")


def _normalize_rows(data_value: Any) -> list[dict[str, Any]]:
    """Validate and normalize a resolved ``data`` value into row mappings.

    Args:
        data_value: ``None`` (no rows) or a non-string sequence of rows.

    Returns:
        Normalized row mappings, empty when ``data_value`` is ``None``.

    Raises:
        TypeError: When ``data_value`` is not a sequence of rows, or a
            row has an unsupported shape.

    """
    if data_value is None:
        return []
    if isinstance(data_value, (str, bytes, bytearray, memoryview)):
        raise TypeError(f"data must be a sequence of rows, got {type(data_value).__name__}")
    if isinstance(data_value, Mapping) or not isinstance(data_value, Sequence):
        raise TypeError(f"data must be a sequence of rows, got {type(data_value).__name__}")
    return [_normalize_row(row) for row in data_value]


def _query_result_class() -> type[QueryResult[Any]] | None:
    """Return the runtime query result class when the data package is loaded.

    Returns:
        The query result class, or ``None`` when ``webcompy.data`` has not
        been imported yet. Importing is never triggered here.

    """
    module = sys.modules.get("webcompy.data")
    if module is None:
        return None
    candidate = getattr(module, "QueryResult", None)
    return candidate if isinstance(candidate, type) else None


def _is_query_result(candidate: Any) -> bool:
    """Return whether ``candidate`` is a reactive query result.

    Detection uses the already-loaded data package class when available,
    otherwise structural duck-typing: all six query signals must satisfy
    ``isinstance(..., SignalBase)`` and ``refetch`` must be callable.

    Args:
        candidate: Value to inspect.

    Returns:
        ``True`` when ``candidate`` is a query result.

    """
    if candidate is None or isinstance(
        candidate,
        (str, bytes, bytearray, memoryview, Mapping, Sequence, SignalBase),
    ):
        return False
    query_class = _query_result_class()
    if query_class is not None:
        with contextlib.suppress(Exception):
            if isinstance(candidate, query_class):
                return True
    for attr_name in _QUERY_SIGNAL_ATTRS:
        if not isinstance(getattr(candidate, attr_name, None), SignalBase):
            return False
    return callable(getattr(candidate, "refetch", None))


def _discover_columns(rows: list[dict[str, Any]]) -> list[Any]:
    """Return the union of row keys in first-seen insertion order.

    Args:
        rows: Normalized row mappings.

    Returns:
        Column keys in first-seen order.

    """
    seen: dict[Any, None] = {}
    for row in rows:
        for key in row:
            seen.setdefault(key, None)
    return list(seen)


def _numeric_columns(rows: list[dict[str, Any]], columns: list[Any]) -> list[Any]:
    """Return columns holding at least one finite non-``bool`` numeric cell.

    Args:
        rows: Normalized row mappings.
        columns: Candidate column keys.

    Returns:
        The numeric column keys in discovery order.

    """
    return [column for column in columns if any(_finite_float(row.get(column)) is not None for row in rows)]


def _x_is_numeric(rows: list[dict[str, Any]], x_column: Any) -> bool:
    """Return whether explicit ``x`` values select a linear numeric scale.

    Every non-``None`` finite ``x`` must be a non-``bool`` number; numeric
    non-finite values (``NaN``/infinities/huge integers) are ignored when
    deciding the mode.

    Args:
        rows: Normalized row mappings.
        x_column: The explicit ``x`` column key.

    Returns:
        ``True`` when the numeric scale applies.

    """
    for row in rows:
        value = row.get(x_column)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
    return True


def _domain_for(values: list[float], *, zero_anchor: bool) -> tuple[float, float]:
    """Compute a scale domain from finite values with degenerate padding.

    Args:
        values: Finite domain source values.
        zero_anchor: Whether non-constant and constant domains anchor at 0.

    Returns:
        The ``(low, high)`` domain with ``low < high``.

    """
    low = min(values)
    high = max(values)
    if low == high:
        value = low
        if zero_anchor:
            if value > 0:
                return (0.0, value + 1.0)
            if value < 0:
                return (value - 1.0, 0.0)
            return (0.0, 1.0)
        if value == 0:
            return (0.0, 1.0)
        return (value - 1.0, value + 1.0)
    if zero_anchor:
        return (min(0.0, low), max(0.0, high))
    return (low, high)


def _resolve_model(
    rows: list[dict[str, Any]],
    kind: str,
    x_prop: Any,
    y_prop: Any,
) -> dict[str, Any] | None:
    """Resolve series columns, scales, and pixel geometry for one chart.

    Args:
        rows: Normalized row mappings.
        kind: Chart kind (``line``, ``bar``, ``area``, or ``scatter``).
        x_prop: Validated ``x`` prop value.
        y_prop: Validated ``y`` prop value.

    Returns:
        The chart model with SVG element descriptors, or ``None`` when the
        dataset renders as empty (no series or no finite plotted points).

    """
    columns = _discover_columns(rows)
    column_set = set(columns)
    numeric = _numeric_columns(rows, columns)

    requested_y: list[Any] | None
    if y_prop is None:
        requested_y = None
    elif isinstance(y_prop, str):
        requested_y = [y_prop]
    else:
        requested_y = list(dict.fromkeys(y_prop))

    if x_prop is not None and x_prop not in column_set:
        return None

    x_column: Any = x_prop
    y_columns: list[Any]
    x_mode: str

    def _explicit_y() -> list[Any] | None:
        """Return present requested columns, or ``None`` when empty."""
        if not requested_y:
            return None
        present = [column for column in requested_y if column in column_set]
        return present or None

    if kind == "scatter":
        if x_prop is None and requested_y is None:
            if len(numeric) >= 2:
                x_column = numeric[0]
                y_columns = numeric[1:]
                x_mode = "numeric"
            elif len(numeric) == 1:
                y_columns = list(numeric)
                x_mode = "index"
            else:
                return None
        elif x_prop is None:
            resolved_y = _explicit_y()
            if resolved_y is None:
                return None
            y_columns = resolved_y
            x_mode = "index"
        else:
            x_mode = "numeric"
            if requested_y is None:
                y_columns = [column for column in numeric if column != x_column]
            else:
                resolved_y = _explicit_y()
                if resolved_y is None:
                    return None
                y_columns = resolved_y
            if not y_columns:
                return None
    else:
        if requested_y is None:
            y_columns = [column for column in numeric if column != x_column]
            if not y_columns:
                return None
        else:
            resolved_y = _explicit_y()
            if resolved_y is None:
                return None
            y_columns = resolved_y
        if x_prop is None:
            x_mode = "index"
        elif kind == "bar":
            x_mode = "categorical"
        else:
            x_mode = "numeric" if _x_is_numeric(rows, x_column) else "categorical"

    positions: list[float | None] = []
    slot_counter = 0
    for row_index, row in enumerate(rows):
        if x_mode == "index":
            positions.append(float(row_index))
        elif x_mode == "categorical":
            raw_x = row.get(x_column)
            if raw_x is None or _is_nonfinite_numeric(raw_x):
                positions.append(None)
            else:
                positions.append(float(slot_counter))
                slot_counter += 1
        else:
            positions.append(_finite_float(row.get(x_column)))

    per_series: list[list[tuple[float, float] | None]] = []
    for column in y_columns:
        entries: list[tuple[float, float] | None] = []
        for row_index, row in enumerate(rows):
            position = positions[row_index]
            y_value = _finite_float(row.get(column))
            if position is None or y_value is None:
                entries.append(None)
            else:
                entries.append((position, y_value))
        per_series.append(entries)

    plotted = [entry for entries in per_series for entry in entries if entry is not None]
    if not plotted:
        return None

    x_domain = _domain_for([entry[0] for entry in plotted], zero_anchor=False)
    y_domain = _domain_for(
        [entry[1] for entry in plotted],
        zero_anchor=kind in ("bar", "area"),
    )

    def _scale_x(value: float) -> float:
        """Map a domain x value to a pixel coordinate."""
        span = x_domain[1] - x_domain[0]
        return _PLOT_LEFT + (value - x_domain[0]) / span * (_PLOT_RIGHT - _PLOT_LEFT)

    def _scale_y(value: float) -> float:
        """Map a domain y value to a pixel coordinate."""
        span = y_domain[1] - y_domain[0]
        return _PLOT_BOTTOM - (value - y_domain[0]) / span * (_PLOT_BOTTOM - _PLOT_TOP)

    def _x_label(row_index: int) -> str:
        """Format the x label for a row."""
        if x_mode == "index":
            return str(row_index)
        return _fmt_number(rows[row_index].get(x_column))

    def _point_info(series_index: int, row_index: int, y_value: float) -> dict[str, Any]:
        """Build the accessible point info for one data marker.

        Args:
            series_index: Index of the plotted series.
            row_index: Index of the source row.
            y_value: Finite plotted y value.

        Returns:
            Marker key and series, x, and y labels for tooltip linkage.

        """
        x_label = _x_label(row_index)
        y_label = _fmt_number(y_value)
        series_name = str(y_columns[series_index])
        return {
            "key": f"{series_index}:{row_index}",
            "series": series_name,
            "x": x_label,
            "y": y_label,
            "label": f"{series_name}: x={x_label}, y={y_label}",
        }

    series_names = [str(column) for column in y_columns]
    elements: list[dict[str, Any]] = []
    zero_py = _scale_y(0.0) if kind in ("bar", "area") else None

    if kind == "bar":
        n_slots = slot_counter if x_mode == "categorical" else len(rows)
        slot_width = (_PLOT_RIGHT - _PLOT_LEFT) / max(1, n_slots)
        group_width = slot_width * 0.8
        bar_width = group_width / len(y_columns)
        for series_index, entries in enumerate(per_series):
            for row_index, entry in enumerate(entries):
                if entry is None:
                    continue
                slot = int(entry[0])
                y_value = entry[1]
                value_py = _scale_y(y_value)
                assert zero_py is not None
                rect_x = _PLOT_LEFT + slot * slot_width + (slot_width - group_width) / 2 + series_index * bar_width
                point_info = _point_info(series_index, row_index, y_value)
                elements.append(
                    {
                        "tag": "rect",
                        "attrs": {
                            "x": _fmt_coord(rect_x),
                            "y": _fmt_coord(min(zero_py, value_py)),
                            "width": _fmt_coord(bar_width),
                            "height": _fmt_coord(abs(zero_py - value_py)),
                            "data-series-index": str(series_index % 8),
                            "tabindex": "0",
                            "aria-label": point_info["label"],
                        },
                        "marker_key": point_info["key"],
                        "point_info": point_info,
                    }
                )
    elif kind == "scatter":
        for series_index, entries in enumerate(per_series):
            for row_index, entry in enumerate(entries):
                if entry is None:
                    continue
                point_info = _point_info(series_index, row_index, entry[1])
                elements.append(
                    {
                        "tag": "circle",
                        "attrs": {
                            "cx": _fmt_coord(_scale_x(entry[0])),
                            "cy": _fmt_coord(_scale_y(entry[1])),
                            "r": "4",
                            "data-series-index": str(series_index % 8),
                            "tabindex": "0",
                            "aria-label": point_info["label"],
                        },
                        "marker_key": point_info["key"],
                        "point_info": point_info,
                    }
                )
    else:
        for series_index, entries in enumerate(per_series):
            runs: list[list[tuple[int, float, float]]] = []
            current: list[tuple[int, float, float]] = []
            for row_index, entry in enumerate(entries):
                if entry is None:
                    if current:
                        runs.append(current)
                        current = []
                else:
                    current.append((row_index, entry[0], entry[1]))
            if current:
                runs.append(current)
            for run in runs:
                points = [(_scale_x(item[1]), _scale_y(item[2])) for item in run]
                line_d = "M " + " L ".join(f"{_fmt_coord(px)} {_fmt_coord(py)}" for px, py in points)
                if kind == "line":
                    elements.append(
                        {
                            "tag": "path",
                            "attrs": {
                                "d": line_d,
                                "data-series-index": str(series_index % 8),
                            },
                        }
                    )
                else:
                    assert zero_py is not None
                    fill_d = (
                        line_d
                        + " L "
                        + " L ".join(f"{_fmt_coord(px)} {_fmt_coord(zero_py)}" for px, _py in reversed(points))
                        + " Z"
                    )
                    elements.append(
                        {
                            "tag": "path",
                            "attrs": {
                                "d": fill_d,
                                "data-series-index": str(series_index % 8),
                            },
                        }
                    )
                    elements.append(
                        {
                            "tag": "path",
                            "attrs": {
                                "d": line_d,
                                "data-area-stroke": str(series_index % 8),
                            },
                        }
                    )
            for row_index, entry in enumerate(entries):
                if entry is None:
                    continue
                point_info = _point_info(series_index, row_index, entry[1])
                elements.append(
                    {
                        "tag": "circle",
                        "attrs": {
                            "cx": _fmt_coord(_scale_x(entry[0])),
                            "cy": _fmt_coord(_scale_y(entry[1])),
                            "r": "4",
                            "data-series-index": str(series_index % 8),
                            "tabindex": "0",
                            "aria-label": point_info["label"],
                        },
                        "marker_key": point_info["key"],
                        "point_info": point_info,
                    }
                )

    pre_elements: list[dict[str, Any]] = [
        {
            "tag": "line",
            "attrs": {
                "x1": _fmt_coord(_PLOT_LEFT),
                "y1": _fmt_coord(_PLOT_BOTTOM),
                "x2": _fmt_coord(_PLOT_RIGHT),
                "y2": _fmt_coord(_PLOT_BOTTOM),
            },
        },
        {
            "tag": "line",
            "attrs": {
                "x1": _fmt_coord(_PLOT_LEFT),
                "y1": _fmt_coord(_PLOT_TOP),
                "x2": _fmt_coord(_PLOT_LEFT),
                "y2": _fmt_coord(_PLOT_BOTTOM),
            },
        },
    ]
    if zero_py is not None:
        pre_elements.append(
            {
                "tag": "line",
                "attrs": {
                    "x1": _fmt_coord(_PLOT_LEFT),
                    "y1": _fmt_coord(zero_py),
                    "x2": _fmt_coord(_PLOT_RIGHT),
                    "y2": _fmt_coord(zero_py),
                },
            }
        )

    tick_elements: list[dict[str, Any]] = []
    y_tick_values = [y_domain[0], (y_domain[0] + y_domain[1]) / 2, y_domain[1]]
    for tick_value in dict.fromkeys(y_tick_values):
        tick_py = _scale_y(tick_value)
        tick_elements.append(
            {
                "tag": "line",
                "attrs": {
                    "x1": _fmt_coord(_PLOT_LEFT - 6),
                    "y1": _fmt_coord(tick_py),
                    "x2": _fmt_coord(_PLOT_LEFT),
                    "y2": _fmt_coord(tick_py),
                },
            }
        )
        tick_elements.append(
            {
                "tag": "text",
                "attrs": {
                    "x": _fmt_coord(_PLOT_LEFT - 8),
                    "y": _fmt_coord(tick_py + 4),
                    "text-anchor": "end",
                },
                "text": _fmt_number(tick_value),
            }
        )

    x_tick_points: list[tuple[float, str]] = []
    if kind == "bar":
        n_slots = slot_counter if x_mode == "categorical" else len(rows)
        bar_slot_width = (_PLOT_RIGHT - _PLOT_LEFT) / max(1, n_slots)
        if x_mode == "categorical":
            kept_rows = [row_index for row_index, position in enumerate(positions) if position is not None]
            slot_labels = [_fmt_number(rows[row_index].get(x_column)) for row_index in kept_rows]
        else:
            slot_labels = [str(slot) for slot in range(n_slots)]
        if n_slots <= 12:
            x_tick_points = [(_PLOT_LEFT + (slot + 0.5) * bar_slot_width, slot_labels[slot]) for slot in range(n_slots)]
        elif slot_labels:
            x_tick_points = [
                (_PLOT_LEFT + 0.5 * bar_slot_width, slot_labels[0]),
                (_PLOT_RIGHT - 0.5 * bar_slot_width, slot_labels[-1]),
            ]
    elif x_mode == "categorical":
        kept_rows = [row_index for row_index, position in enumerate(positions) if position is not None]
        plotted_slots = [
            (slot, row_index) for slot, row_index in enumerate(kept_rows) if x_domain[0] <= float(slot) <= x_domain[1]
        ]
        if len(plotted_slots) <= 12:
            x_tick_points = [
                (_scale_x(float(slot)), _fmt_number(rows[row_index].get(x_column))) for slot, row_index in plotted_slots
            ]
        elif plotted_slots:
            first_slot, first_row = plotted_slots[0]
            last_slot, last_row = plotted_slots[-1]
            x_tick_points = [
                (_scale_x(float(first_slot)), _fmt_number(rows[first_row].get(x_column))),
                (_scale_x(float(last_slot)), _fmt_number(rows[last_row].get(x_column))),
            ]
    else:
        for tick_value in dict.fromkeys([x_domain[0], (x_domain[0] + x_domain[1]) / 2, x_domain[1]]):
            x_tick_points.append((_scale_x(tick_value), _fmt_number(tick_value)))

    for tick_px, tick_label in x_tick_points:
        tick_elements.append(
            {
                "tag": "line",
                "attrs": {
                    "x1": _fmt_coord(tick_px),
                    "y1": _fmt_coord(_PLOT_BOTTOM),
                    "x2": _fmt_coord(tick_px),
                    "y2": _fmt_coord(_PLOT_BOTTOM + 6),
                },
            }
        )
        tick_elements.append(
            {
                "tag": "text",
                "attrs": {
                    "x": _fmt_coord(tick_px),
                    "y": _fmt_coord(_PLOT_BOTTOM + 18),
                    "text-anchor": "middle",
                },
                "text": tick_label,
            }
        )

    return {
        "series_names": series_names,
        "elements": elements,
        "pre_elements": pre_elements,
        "tick_elements": tick_elements,
        "x_domain": x_domain,
        "y_domain": y_domain,
    }


def _aria_label_for(props: Mapping[str, Any], fallback: str) -> str:
    """Resolve the svg ``aria-label`` from props with blank-string fallback.

    Args:
        props: Chart props mapping.
        fallback: Chart type fallback label.

    Returns:
        The effective aria label.

    """
    for key in ("aria_label", "title"):
        value = props.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return fallback


def _inject_scheduler() -> Any:
    """Return the async scheduler port when available, else ``None``.

    Returns:
        The scheduler port, or ``None``.

    """
    try:
        return inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    except Exception:
        return None


def build_chart(
    kind: str,
    props: Mapping[str, Any],
    *,
    default_prefix: str,
    fallback_label: str,
    context: Any = None,
) -> Any:
    """Build a chart element tree for one chart component invocation.

    Args:
        kind: Chart kind (``line``, ``bar``, ``area``, or ``scatter``).
        props: Component props mapping.
        default_prefix: Headless class prefix used when no themed prefix
            prop is present.
        fallback_label: Chart type fallback aria label.
        context: Component context of the invoking chart component,
            used to derive the per-instance tooltip id.

    Returns:
        The rendered chart root element. Legacy class props, invalid
        axis props, and invalid initially resolved data raise
        ``TypeError`` through the validating helpers.

    """
    reject_legacy_class_props(props)
    prefix_value = props.get("_chart_prefix")
    prefix = prefix_value if isinstance(prefix_value, str) and prefix_value else default_prefix

    x_prop = props.get("x")
    y_prop = props.get("y")
    _validate_axis_props(x_prop, y_prop)
    title = props.get("title")
    legend_prop = props.get("legend")

    setup_scheduler = _inject_scheduler()

    try:
        dom_port = inject(DOM_PORT_KEY, default=None)
    except Exception:
        dom_port = None

    tooltip_id = component_dom_id(f"{kind}-tooltip", context)
    active_tooltip: Signal[dict[str, Any] | None] = Signal(None)
    doc_keydown_cleanup: list[Callable[[], None] | None] = [None]
    doc_focusout_cleanup: list[Callable[[], None] | None] = [None]

    def _detach_doc_keydown() -> None:
        """Remove the document keydown and focusout listeners, if attached."""
        if doc_keydown_cleanup[0] is not None:
            cleanup = doc_keydown_cleanup[0]
            doc_keydown_cleanup[0] = None
            with contextlib.suppress(Exception):
                cleanup()
        if doc_focusout_cleanup[0] is not None:
            focusout_cleanup = doc_focusout_cleanup[0]
            doc_focusout_cleanup[0] = None
            with contextlib.suppress(Exception):
                focusout_cleanup()

    def _clear_tooltip() -> None:
        """Hide the active tooltip and detach the document keydown listener."""
        active_tooltip.value = None
        _detach_doc_keydown()

    def _on_doc_keydown(ev: Any) -> None:
        """Dismiss an open tooltip on Escape at the document capture phase.

        Args:
            ev: Keydown event object.

        """
        if active_tooltip.value is None:
            return
        key = str(getattr(ev, "key", "") or "")
        if key == "Escape":
            _clear_tooltip()
            if hasattr(ev, "stopPropagation"):
                ev.stopPropagation()

    def _on_marker_keydown(ev: Any) -> None:
        """Dismiss an open tooltip on Escape from a focused marker.

        Args:
            ev: Keydown event object.

        """
        _on_doc_keydown(ev)

    def _attach_doc_keydown() -> None:
        """Attach the capture-phase document keydown and focusout listeners."""
        if doc_keydown_cleanup[0] is not None:
            return
        if dom_port is None:
            return
        with contextlib.suppress(Exception):
            doc_keydown_cleanup[0] = dom_port.add_document_event_listener(
                "keydown",
                _on_doc_keydown,
                capture=True,
            )
        if doc_focusout_cleanup[0] is None:
            with contextlib.suppress(Exception):
                doc_focusout_cleanup[0] = dom_port.add_document_event_listener(
                    "focusout",
                    _on_doc_focusout,
                )

    def _open_tooltip(point_info: dict[str, Any], *, focus_pinned: bool = False) -> None:
        """Show the tooltip for one marker and attach the document listeners.

        Args:
            point_info: Marker point info carrying series, x, and y labels.
            focus_pinned: Whether focus opened the tooltip, so it stays
                open while focus remains on any chart marker.

        """
        active = dict(point_info)
        active["focus_pinned"] = focus_pinned
        active_tooltip.value = active
        _attach_doc_keydown()

    def _clear_tooltip_for(point_info: dict[str, Any]) -> None:
        """Hide the tooltip only when it still shows the given marker.

        Args:
            point_info: Marker point info whose tooltip may be hidden.

        """
        active = active_tooltip.value
        if active is not None and active.get("key") == point_info.get("key"):
            _clear_tooltip()

    def _is_chart_marker_node(node: Any) -> bool:
        """Return whether ``node`` is a focusable chart data marker of this chart.

        Args:
            node: Candidate DOM node.

        Returns:
            ``True`` for circle and rect markers of this chart with a
            series index.

        """
        if node is None:
            return False
        tag = str(getattr(node, "nodeName", "") or getattr(node, "tagName", "") or "").lower()
        if tag not in ("circle", "rect"):
            return False
        get_attr = getattr(node, "getAttribute", None)
        if not callable(get_attr):
            return False
        with contextlib.suppress(Exception):
            if str(get_attr("tabindex")) == "0":
                series_index = get_attr("data-series-index")
                if str(get_attr("data-chart-id")) == tooltip_id:
                    return series_index is not None and str(series_index) not in ("jsnull", "None", "null")
        return False

    def _clear_tooltip_on_blur(ev: Any, point_info: dict[str, Any]) -> None:
        """Hide a marker tooltip on blur unless focus moves to another marker.

        Args:
            ev: Blur event object.
            point_info: Marker point info whose tooltip may be hidden.

        """
        active = active_tooltip.value
        if active is None or active.get("key") != point_info.get("key"):
            return
        related = ev.get("relatedTarget") if isinstance(ev, dict) else getattr(ev, "relatedTarget", None)
        if related is not None and _is_chart_marker_node(related):
            return
        _clear_tooltip()

    def _on_doc_focusout(ev: Any) -> None:
        """Close a focus-pinned tooltip when focus leaves every chart marker.

        Args:
            ev: Focusout event object bubbling from a chart marker.

        """
        active = active_tooltip.value
        if active is None or not active.get("focus_pinned"):
            return
        target = ev.get("target") if isinstance(ev, dict) else getattr(ev, "target", None)
        if not _is_chart_marker_node(target):
            return
        related = ev.get("relatedTarget") if isinstance(ev, dict) else getattr(ev, "relatedTarget", None)
        if related is not None and _is_chart_marker_node(related):
            return
        _clear_tooltip()

    data_raw = props.get("data")
    unwrapped = data_raw.value if isinstance(data_raw, SignalBase) else data_raw
    query: Any = unwrapped if _is_query_result(unwrapped) else None

    internal_rows: Signal[list[dict[str, Any]]] = Signal([])
    consumers: list[Any] = []
    marker_computeds: list[Any] = []

    def _destroy_marker_computeds() -> None:
        """Destroy the per-render marker computeds held by this chart."""
        for computed in marker_computeds:
            with contextlib.suppress(Exception):
                consumer_destroy(computed)
        marker_computeds.clear()

    def _destroy_consumers() -> None:
        """Destroy the signal subscriptions held by this chart."""
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)
        consumers.clear()
        _destroy_marker_computeds()

    def _register_observer(signal_obj: Any, handler: Any) -> None:
        """Register a cleanup-tracked observer on ``signal_obj``.

        Args:
            signal_obj: Signal to observe.
            handler: Callback invoked after each update.

        """
        with contextlib.suppress(Exception):
            consumers.append(signal_obj.on_after_updating(handler))

    if query is not None:
        last_qr_state: list[Any] = [None]

        def _qr_deferred() -> bool:
            """Return whether query data validation is deferred."""
            return query.error.value is not None or bool(query.is_loading.value)

        def _qr_observer(_value: Any = None) -> None:
            """Validate query data once loading/error have cleared."""
            raw_data = query.data.value
            deferred = query.error.value is not None or bool(query.is_loading.value)
            state_key = (query.data.version, deferred)
            if state_key == last_qr_state[0]:
                return
            last_qr_state[0] = state_key
            if deferred:
                _clear_tooltip()
                _destroy_marker_computeds()
                return
            try:
                normalized = _normalize_rows(raw_data)
            except TypeError:
                _clear_tooltip()
                _destroy_marker_computeds()
                internal_rows.value = []
                raise
            _clear_tooltip()
            if not normalized:
                _destroy_marker_computeds()
            internal_rows.value = normalized

        if _qr_deferred():
            internal_rows.value = []
        else:
            internal_rows.value = _normalize_rows(query.data.value)
        last_qr_state[0] = (query.data.version, _qr_deferred())
        _register_observer(query.data, _qr_observer)
        _register_observer(query.is_loading, _qr_observer)
        _register_observer(query.error, _qr_observer)
    elif isinstance(data_raw, SignalBase):

        def _signal_observer(_value: Any = None) -> None:
            """Validate live signal rows, writing empty rows before raising."""
            try:
                normalized = _normalize_rows(data_raw.value)
            except TypeError:
                _clear_tooltip()
                _destroy_marker_computeds()
                internal_rows.value = []
                raise
            _clear_tooltip()
            if not normalized:
                _destroy_marker_computeds()
            internal_rows.value = normalized

        internal_rows.value = _normalize_rows(data_raw.value)
        _register_observer(data_raw, _signal_observer)
    else:
        internal_rows.value = _normalize_rows(data_raw)

    with contextlib.suppress(Exception):
        _register_before_destroy_chained(_destroy_consumers)
    with contextlib.suppress(Exception):
        _register_before_destroy_chained(_detach_doc_keydown)

    def _on_retry(_event_obj: Any = None) -> None:
        """Schedule a contained query ``refetch()`` on retry click."""
        if query is None:
            return
        refetch = getattr(query, "refetch", None)
        if not callable(refetch):
            return

        async def _run_refetch() -> None:
            """Await the refetch, routing failures to the error pipeline."""
            try:
                result = refetch()
                if inspect.isawaitable(result):
                    await result
            except Exception as err:
                from webcompy.elements.types._error_boundary import report_unhandled_error

                report_unhandled_error(err)

        coro = _run_refetch()
        scheduler = setup_scheduler if setup_scheduler is not None else _inject_scheduler()
        if scheduler is not None:
            try:
                scheduler.schedule(coro, render=False)
                return
            except Exception as err:
                with contextlib.suppress(Exception):
                    coro.close()
                from webcompy.elements.types._error_boundary import report_unhandled_error

                report_unhandled_error(err)
                return
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            warnings.warn(
                "webcompy.ui: no AsyncSchedulerPort or running event loop; dropping scheduled coroutine",
                RuntimeWarning,
                stacklevel=2,
            )
            coro.close()
            return
        _aio_run_task(coro)

    model_computed: Any = use_computed(lambda: _resolve_model(list(internal_rows.value or []), kind, x_prop, y_prop))

    def _state_str() -> str:
        """Return the effective chart root state."""
        if query is not None:
            if query.error.value is not None:
                return "error"
            if bool(query.is_loading.value):
                return "loading"
        return "ready" if model_computed.value is not None else "empty"

    state_computed: Any = use_computed(_state_str)
    error_case: Any = use_computed(lambda: state_computed.value == "error")
    loading_case: Any = use_computed(lambda: state_computed.value == "loading")
    empty_case: Any = use_computed(lambda: state_computed.value == "empty")
    fetching_computed: Any = use_computed(
        lambda: (
            "true" if state_computed.value == "ready" and query is not None and bool(query.is_fetching.value) else False
        )
    )
    stale_computed: Any = use_computed(
        lambda: (
            "true" if state_computed.value == "ready" and query is not None and bool(query.is_stale.value) else False
        )
    )
    ready_items: Any = use_computed(lambda: [model_computed.value] if model_computed.value is not None else [])

    def _tooltip_text() -> str:
        """Return the active tooltip text, or an empty string when closed."""
        info = active_tooltip.value
        if info is None:
            return ""
        label = info.get("label")
        if isinstance(label, str) and label:
            return label
        return f"{info.get('series', '')}: x={info.get('x', '')}, y={info.get('y', '')}"

    tooltip_open_case: Any = use_computed(lambda: active_tooltip.value is not None)
    tooltip_text_computed: Any = use_computed(_tooltip_text)

    def _error_text() -> str:
        """Compose the error message from the query error."""
        error_value = query.error.value if query is not None else None
        detail = str(error_value) if error_value is not None else "An error occurred"
        return f"Error: {detail}"

    error_text_computed: Any = use_computed(_error_text)

    def _descriptor_element(descriptor: dict[str, Any]) -> Any:
        """Build one SVG element from a model descriptor.

        Args:
            descriptor: Element descriptor with tag, attrs, and text.

        Returns:
            The created SVG element.

        """
        attrs: dict[str, Any] = {}
        tag = str(descriptor["tag"])
        cls_value: str | None = None
        if tag == "line":
            cls_value = f"{prefix}-axis"
        elif tag == "text":
            cls_value = f"{prefix}-tick"
        elif tag == "path" and "data-area-stroke" in descriptor["attrs"]:
            cls_value = f"{prefix}-series-stroke"
        elif tag == "path" and kind == "area":
            cls_value = f"{prefix}-series-fill"
        elif tag == "path":
            cls_value = f"{prefix}-series-line"
        elif tag == "circle" or tag == "rect":
            cls_value = f"{prefix}-marker"
        if cls_value is not None:
            attrs["class"] = cls_value
        attrs.update(descriptor["attrs"])
        if tag == "circle" or tag == "rect":
            point_info_raw = descriptor.get("point_info")
            if isinstance(point_info_raw, dict):
                point_info: dict[str, Any] = point_info_raw
            else:
                fallback_label_text = str(attrs.get("aria-label", ""))
                point_info = {
                    "key": fallback_label_text,
                    "series": "",
                    "x": "",
                    "y": "",
                    "label": fallback_label_text,
                }
            marker_key = str(point_info.get("key", ""))
            marker_computed = Computed(
                lambda marker_key=marker_key: (
                    tooltip_id
                    if active_tooltip.value is not None and active_tooltip.value.get("key") == marker_key
                    else False
                )
            )
            marker_computeds.append(marker_computed)
            attrs["aria-describedby"] = marker_computed
            attrs["data-chart-id"] = tooltip_id
            attrs[event("mouseenter")] = lambda _ev, info=point_info: _open_tooltip(info)
            attrs[event("mouseleave")] = lambda _ev, info=point_info: _clear_tooltip_for(info)
            attrs[event("focus")] = lambda _ev, info=point_info: _open_tooltip(info, focus_pinned=True)
            attrs[event("blur")] = lambda _ev, info=point_info: _clear_tooltip_on_blur(_ev, info)
            attrs[event("keydown")] = _on_marker_keydown
        text = descriptor.get("text")
        if text is not None:
            return create_element(tag, attrs, str(text))
        return create_element(tag, attrs)

    def _build_ready_content(model: dict[str, Any]) -> Any:
        """Build title, svg, legend, and tooltip regions for a ready model.

        Args:
            model: Resolved chart model.

        Returns:
            The ready-state content wrapper element.

        """
        _destroy_marker_computeds()
        children: list[Any] = []
        if isinstance(title, str) and title.strip():
            children.append(create_element("div", {"class": f"{prefix}-title"}, title))

        svg_children: list[Any] = []
        for descriptor in model["pre_elements"]:
            svg_children.append(_descriptor_element(descriptor))
        for descriptor in model["tick_elements"]:
            svg_children.append(_descriptor_element(descriptor))
        for descriptor in model["elements"]:
            svg_children.append(_descriptor_element(descriptor))

        svg_attrs: dict[str, Any] = {
            "viewBox": f"0 0 {_fmt_coord(_VIEW_WIDTH)} {_fmt_coord(_VIEW_HEIGHT)}",
            "role": "group",
            "aria-label": _aria_label_for(props, fallback_label),
            "class": cls_attr(f"{prefix}-svg", props.get("cls_svg", None)),
        }
        children.append(create_element("svg", svg_attrs, *svg_children))

        series_names: list[str] = list(model["series_names"])
        show_legend = len(series_names) > 1 if legend_prop is None else bool(legend_prop)
        if show_legend:
            legend_items: list[Any] = []
            for series_index, series_name in enumerate(series_names):
                legend_items.append(
                    create_element(
                        "span",
                        {
                            "class": f"{prefix}-legend-item",
                            "data-series-index": str(series_index % 8),
                        },
                        create_element(
                            "span",
                            {"class": f"{prefix}-legend-swatch", "aria-hidden": "true"},
                        ),
                        series_name,
                    )
                )
            children.append(
                create_element(
                    "div",
                    {"class": cls_attr(f"{prefix}-legend", props.get("cls_legend", None))},
                    *legend_items,
                )
            )

        def _make_tooltip() -> Any:
            """Build the active tooltip element with reactive text."""
            return create_element(
                "div",
                {"id": tooltip_id, "role": "tooltip"},
                tooltip_text_computed,
            )

        children.append(
            create_element(
                "div",
                {"class": cls_attr(f"{prefix}-tooltip", props.get("cls_tooltip", None))},
                switch({"case": tooltip_open_case, "generator": _make_tooltip}),
            )
        )
        return create_element("div", {"class": f"{prefix}-content"}, *children)

    def _make_error() -> Any:
        """Build the error status region with its Retry action."""
        status_children: list[Any] = [
            create_element("span", {"class": f"{prefix}-status-text"}, error_text_computed),
        ]
        if query is not None:
            status_children.append(
                create_element(
                    "button",
                    {
                        "type": "button",
                        "class": f"{prefix}-retry",
                        event("click"): lambda _ev: _on_retry(_ev),
                    },
                    "Retry",
                )
            )
        return create_element("div", {"class": f"{prefix}-status"}, *status_children)

    def _make_loading() -> Any:
        """Build the loading status region."""
        return create_element("div", {"class": f"{prefix}-status", "role": "status"}, "Loading…")

    def _make_empty() -> Any:
        """Build the empty status region."""
        return create_element("div", {"class": f"{prefix}-status"}, "No data available")

    def _make_ready() -> Any:
        """Build the ready content, rebuilt when the model changes."""
        return repeat(ready_items, lambda model: _build_ready_content(model))

    root_children: list[Any] = [
        switch(
            {"case": error_case, "generator": _make_error},
            {"case": loading_case, "generator": _make_loading},
            {"case": empty_case, "generator": _make_empty},
            default=_make_ready,
        )
    ]
    root_attrs: dict[str, Any] = {
        "class": cls_attr(prefix, props.get("cls", None)),
        "data-state": state_computed,
        "data-fetching": fetching_computed,
        "data-stale": stale_computed,
    }
    return create_element("div", root_attrs, *root_children)
