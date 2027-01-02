"""Headless DataTable component rendering tabular data with a filter-sort-paginate pipeline."""

from __future__ import annotations

import contextlib
import csv
import dataclasses
import inspect
import io
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements import ClassValue, repeat, switch
from webcompy.elements.raw import create_element, event, noderef
from webcompy.elements.types._refference import DomNodeRef
from webcompy.files._helpers import download_text
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, TRANSITION_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._adapters import is_scientific_tabular, normalize_tabular, validate_max_rows
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._pagination import Pagination as HeadlessPagination

__all__ = ["ColumnConfig", "DataTable", "DataTableProps"]


@dataclass(frozen=True)
class ColumnConfig:
    """Configuration for a single data table column.

    Attributes:
        key: Row mapping key identifying the column values.
        label: Header label shown for the column, or ``None`` to fall
            back to ``key``.
        sortable: Whether clicking the header cycles the sort order.
        filterable: Whether the column values participate in text
            filtering.
        formatter: Optional callable formatting a cell value for
            display.
        align: Horizontal alignment of the column cells.

    """

    key: str
    label: str | None = None
    sortable: bool = True
    filterable: bool = True
    formatter: Callable[[Any], str] | None = None
    align: Literal["left", "center", "right"] = "left"


class DataTableProps(TypedDict, total=False):
    """Props accepted by the headless ``DataTable`` component.

    ``filterable``, ``exportable``, ``sortable``, ``selectable``, and
    the presence of ``page_size`` are structural props read once at
    setup; toggling them after mount does not add or remove the toolbar,
    sort buttons, ``aria-sort`` attributes, selection checkboxes, or
    footer pagination.
    """

    data: Any
    columns: Sequence[ColumnConfig]
    row_key: str | Callable[[Any], Any]
    max_rows: int | None
    filter_query: str | SignalBase[Any]
    filterable: bool | SignalBase[bool]
    sortable: bool | SignalBase[bool]
    page_size: int | SignalBase[Any]
    page: int | SignalBase[Any]
    manual: bool | SignalBase[bool]
    manual_pagination: bool | SignalBase[bool] | None
    manual_sorting: bool | SignalBase[bool] | None
    manual_filtering: bool | SignalBase[bool] | None
    total_rows: int | SignalBase[int] | None
    on_page_change: Callable[[int], None] | None
    sort_by: str | None | SignalBase[Any]
    sort_direction: Literal["none", "ascending", "descending"] | SignalBase[Any] | None
    on_sort_change: Callable[[str | None, Literal["none", "ascending", "descending"]], None] | None
    on_filter_change: Callable[[str], None] | None
    filter_debounce_ms: int | None
    on_export: Callable[[], None] | None
    loading: bool | SignalBase[bool]
    fetching: bool | SignalBase[bool]
    selectable: bool | str | SignalBase[Any]
    selected_keys: Sequence[Any] | SignalBase[Any]
    on_selection_change: Callable[[Any], None]
    exportable: bool | SignalBase[bool]
    export_filename: str | SignalBase[Any]
    empty_message: str | SignalBase[Any]
    loading_message: str | SignalBase[Any]
    cls: ClassValue
    cls_toolbar: ClassValue
    cls_table: ClassValue
    cls_thead: ClassValue
    cls_tbody: ClassValue
    cls_row: ClassValue
    cls_cell: ClassValue
    cls_header: ClassValue
    cls_footer: ClassValue
    cls_empty: ClassValue
    cls_loading: ClassValue
    cls_error: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-data-table"
_TOOLBAR_CLASS = "webcompy-headless-data-table-toolbar"
_TABLE_CLASS = "webcompy-headless-data-table-table"
_THEAD_CLASS = "webcompy-headless-data-table-thead"
_TBODY_CLASS = "webcompy-headless-data-table-tbody"
_ROW_CLASS = "webcompy-headless-data-table-row"
_CELL_CLASS = "webcompy-headless-data-table-cell"
_HEADER_CLASS = "webcompy-headless-data-table-header"
_FOOTER_CLASS = "webcompy-headless-data-table-footer"
_EMPTY_CLASS = "webcompy-headless-data-table-empty"
_LOADING_CLASS = "webcompy-headless-data-table-loading"
_ERROR_CLASS = "webcompy-headless-data-table-error"
_FILTER_CLASS = "webcompy-headless-data-table-filter"
_EXPORT_CLASS = "webcompy-headless-data-table-export"
_RETRY_CLASS = "webcompy-headless-data-table-retry"
_STATUS_CLASS = "webcompy-headless-data-table-status"

_QUERY_ATTRS = ("data", "error", "state", "is_loading", "is_fetching", "is_stale", "refetch")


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


def _to_int(raw: Any, default: int) -> int:
    """Convert ``raw`` to an integer.

    Args:
        raw: Plain value or ``SignalBase`` holding the number.
        default: Fallback used when conversion fails.

    Returns:
        The integer value, or ``default`` when not convertible.

    """
    value = _unwrap(raw, None)
    if isinstance(value, bool):
        return int(value)
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        try:
            return int(float(value))  # type: ignore[arg-type]
        except (TypeError, ValueError, OverflowError):
            return default


def _to_bool(raw: Any, default: bool = False) -> bool:
    """Convert ``raw`` to a boolean, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` holding the flag.
        default: Value used when the unwrapped value is ``None``.

    Returns:
        The truthiness of the unwrapped value.

    """
    return bool(_unwrap(raw, default))


def _validate_debounce_ms(raw: Any) -> int:
    """Validate and normalize ``filter_debounce_ms``.

    Args:
        raw: Non-negative integer delay in milliseconds, or ``None`` for ``0``.

    Returns:
        The validated non-negative integer delay in milliseconds.

    Raises:
        TypeError: When ``raw`` is a ``bool`` or not an ``int``.
        ValueError: When ``raw`` is negative.

    """
    if raw is None:
        return 0
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise TypeError(f"filter_debounce_ms must be a non-negative int or None, got {type(raw).__name__}")
    if raw < 0:
        raise ValueError(f"filter_debounce_ms must be non-negative, got {raw}")
    return raw


def _normalize_sort_dir(raw: Any) -> Literal["none", "ascending", "descending"]:
    """Normalize a sort direction string.

    Args:
        raw: Candidate sort direction value.

    Returns:
        ``"ascending"``, ``"descending"``, or ``"none"``.

    """
    if raw == "ascending":
        return "ascending"
    if raw == "descending":
        return "descending"
    return "none"


def _is_query_result(candidate: Any) -> bool:
    """Return whether ``candidate`` duck-types a reactive query result.

    The check is purely structural: the object must expose ``data``,
    ``error``, ``state``, ``is_loading``, ``is_fetching``, ``is_stale``,
    and ``refetch`` attributes, without importing any data-layer module.

    Args:
        candidate: Value to inspect.

    Returns:
        ``True`` when every query-result attribute is present.

    """
    if candidate is None or isinstance(candidate, (str, bytes, bytearray, Mapping, Sequence, SignalBase)):
        return False
    return all(hasattr(candidate, name) for name in _QUERY_ATTRS)


def _selection_key(key: Any) -> Any:
    """Return a hashable selection key for ``key``.

    Args:
        key: Raw row key derived from ``row_key``.

    Returns:
        The key itself when hashable, otherwise its ``repr``.

    """
    try:
        hash(key)
    except TypeError:
        return repr(key)
    return key


def _selection_set(raw: Any) -> set[Any]:
    """Normalize a ``selected_keys`` value into a set of selection keys.

    Args:
        raw: Set, list, tuple, single key, signal holding one of those,
            or ``None``.

    Returns:
        The selected keys as a new set.

    """
    value = _unwrap(raw, None)
    if value is None:
        return set()
    if isinstance(value, (set, frozenset)):
        return {_selection_key(item) for item in value}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return {_selection_key(item) for item in value}
    return {_selection_key(value)}


def _normalize_row(row: Any) -> dict[str, Any]:
    """Normalize one row into a plain mapping using shallow extraction.

    Mappings become ``dict(row)``; dataclass instances contribute their
    fields by reference via ``dataclasses.fields`` (never the recursive
    ``dataclasses.asdict``); objects with a callable ``to_dict`` method
    contribute ``dict(row.to_dict())``.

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

    Delegates validation (raising ``TypeError`` for invalid shapes and
    ``ValueError`` for mismatched column lengths or unsupported array
    dimensionality) to ``normalize_tabular``.

    Args:
        data_value: ``None``, a duck-typed scientific table, or a non-string
            sequence of rows.

    Returns:
        Normalized row mappings, empty when ``data_value`` is ``None``.

    """
    return normalize_tabular(data_value).rows


def _as_column_config(column: Any) -> ColumnConfig:
    """Coerce a column specification into a ``ColumnConfig``.

    Args:
        column: ``ColumnConfig``, mapping spec, or single key string.

    Returns:
        The column configuration.

    """
    if isinstance(column, ColumnConfig):
        return column
    if isinstance(column, Mapping):
        allowed = {"key", "label", "sortable", "filterable", "formatter", "align"}
        kwargs = {name: column[name] for name in allowed if name in column}
        return ColumnConfig(**kwargs)  # type: ignore[arg-type]
    return ColumnConfig(key=str(column))


def _sort_key_for_value(value: Any) -> tuple[Any, Any, Any]:
    """Build a safely comparable sort key for a cell value.

    Numbers sort before strings, other values by their ``str()`` form,
    and ``None`` last in ascending order; mixed types never compare
    directly against each other.

    Args:
        value: Cell value to key.

    Returns:
        A ``(group, numeric, text)`` tuple safe for mixed-type sorting.

    """
    if value is None:
        return (3, 0.0, "")
    if isinstance(value, bool):
        return (0, float(value), "")
    if isinstance(value, (int, float)):
        number = float(value)
        if math.isnan(number):
            return (3, 0.0, "nan")
        return (0, number, "")
    if isinstance(value, str):
        return (1, 0.0, value)
    return (2, 0.0, str(value))


def _event_target(event_obj: Any) -> Any:
    """Return the target node carried by an event.

    Args:
        event_obj: DOM event, mapping, or ``None``.

    Returns:
        The event target, or ``None`` when unavailable.

    """
    if isinstance(event_obj, dict):
        return event_obj.get("target")
    return getattr(event_obj, "target", None)


def _event_text_value(event_obj: Any) -> str:
    """Read the typed text from an input event target.

    Args:
        event_obj: DOM event or mapping carrying the input target.

    Returns:
        The target's current value as text, or an empty string.

    """
    target = _event_target(event_obj)
    if target is None:
        return ""
    raw = getattr(target, "value", None)
    if raw is None:
        getter = getattr(target, "getAttribute", None)
        if callable(getter):
            with contextlib.suppress(Exception):
                raw = getter("value")
    return "" if raw is None else str(raw)


def _event_checked_value(event_obj: Any) -> bool | None:
    """Read the checked property from a checkbox event target.

    Args:
        event_obj: DOM event or mapping carrying the checkbox target.

    Returns:
        The target's ``checked`` property when present, else ``None``
        (the caller then toggles the current selection state).

    """
    target = _event_target(event_obj)
    if target is None:
        return None
    raw = getattr(target, "checked", None)
    if isinstance(raw, bool):
        return raw
    if raw is not None:
        return bool(raw)
    return None


def _row_key_arity(row_key: Any) -> int:
    """Return the cached positional arity of a callable ``row_key``.

    Args:
        row_key: Callable whose positional parameter count is read.

    Returns:
        The number of positional parameters (``2`` when the signature
        cannot be inspected).

    """
    try:
        parameters = [
            param
            for param in inspect.signature(row_key).parameters.values()
            if param.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        return len(parameters)
    except (TypeError, ValueError):
        return 2


def _derive_row_key(row_key: Any, row: Mapping[str, Any], index: int, arity: int | None = None) -> Any:
    """Derive the stable identity key for one normalized row.

    Args:
        row_key: Column name, ``(row, index)`` or ``(row)`` callable,
            or ``None`` to key by position.
        row: Normalized row mapping.
        index: Row position used as the fallback identity.
        arity: Cached positional arity of a callable ``row_key``;
            computed from the signature when omitted.

    Returns:
        The selection-ready (hashable) row key.

    """
    if isinstance(row_key, str):
        if row_key in row:
            return _selection_key(row[row_key])
        return index
    if callable(row_key):
        result: Any = None
        positional = arity if arity is not None else _row_key_arity(row_key)
        if positional >= 2:
            result = row_key(dict(row), index)
        elif positional == 1:
            result = row_key(dict(row))
        else:
            with contextlib.suppress(TypeError):
                result = row_key(dict(row), index)
            if result is None:
                with contextlib.suppress(TypeError):
                    result = row_key(dict(row))
        return _selection_key(result)
    return index


def _format_cell(value: Any, column: ColumnConfig) -> str:
    """Format one cell value for display.

    Args:
        value: Raw cell value.
        column: Column configuration, possibly carrying a formatter.

    Returns:
        The display text; ``None`` renders as an empty string.

    """
    if column.formatter is not None:
        formatted = column.formatter(value)
        return "" if formatted is None else str(formatted)
    return "" if value is None else str(value)


@define_component(custom_element_name="headless-data-table")
def DataTable(context: ComponentContext[DataTableProps]) -> Any:
    """Render tabular data through a filter, sort, paginate pipeline.

    ``data`` accepts a plain or signal sequence of mappings, dataclass
    instances, or ``to_dict`` objects, duck-typed scientific tabular
    objects (``ArrowTableBytes``, PyArrow tables/batches, polars/pandas
    data frames, non-empty columnar mappings, and 1D/2D arrays) without
    importing optional libraries, or a duck-typed reactive query result
    exposing ``data``, ``error``, ``state``, ``is_loading``,
    ``is_fetching``, ``is_stale``, and ``refetch``. Optional
    ``max_rows`` caps materialized rows (``None`` means unlimited).
    Zero-row schemas retain column headers alongside the empty state
    and emit header-only CSV output on export. Invalid shapes raise
    ``TypeError`` or ``ValueError``. Query states render loading, error
    (with a Retry button scheduling ``refetch()`` on the async scheduler
    port), and empty views, while fetching/stale flags surface as root
    indicators. Rows transform in filter, sort, paginate order; sortable
    headers cycle ``aria-sort`` ascending, descending, none (the
    attribute is emitted only on sortable columns of a sortable
    table); inferred columns are the ordered union of schema and row
    keys. ``filterable``, ``exportable``, ``sortable``,
    ``selectable``, and the presence of ``page_size`` are structural
    props read once at setup, so toggling them after mount does not add
    or remove the toolbar, sort buttons, ``aria-sort`` attributes,
    selection checkboxes, or footer pagination (the ``page_size`` value
    itself remains reactive). Selection (keyed by ``row_key``) resets
    whenever the filter query or page changes; and CSV export writes
    filtered and sorted rows through the client download helper unless
    ``on_export`` overrides it. Controlled and manual modes are
    configured through ``manual``, ``manual_pagination``,
    ``manual_sorting``, ``manual_filtering``, ``total_rows``,
    ``on_page_change``, ``sort_by``, ``sort_direction``,
    ``on_sort_change``, ``on_filter_change``, ``filter_debounce_ms``,
    ``loading``, and ``fetching``. When ``manual_pagination`` is enabled
    and ``row_key`` is omitted, rows are keyed by 0-based page-local
    position. Legacy ``class_name``/``class_*`` props and rows with
    unsupported shapes raise ``TypeError``.

    Args:
        context: Component context carrying the data table props plus
            the ``cls`` and ``cls_*`` part props.

    Returns:
        The rendered headless data table element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    any_props: dict[str, Any] = cast("dict[str, Any]", props)

    data_raw = props.get("data")
    columns_raw = props.get("columns")
    max_rows_raw = props.get("max_rows")
    if not isinstance(max_rows_raw, SignalBase):
        validate_max_rows(max_rows_raw)
    row_key_raw = props.get("row_key")
    row_key_callable_arity = (
        _row_key_arity(_unwrap(row_key_raw, None)) if callable(_unwrap(row_key_raw, None)) else None
    )
    filter_query_raw = props.get("filter_query")
    on_selection_change = props.get("on_selection_change")
    on_page_change = props.get("on_page_change")
    on_sort_change = props.get("on_sort_change")
    on_filter_change = props.get("on_filter_change")
    on_export_cb = props.get("on_export")
    debounce_ms = _validate_debounce_ms(props.get("filter_debounce_ms"))
    setup_transition_port: Any = None
    with contextlib.suppress(Exception):
        setup_transition_port = inject(TRANSITION_PORT_KEY, default=None)

    external_filter_signal: Any = filter_query_raw if isinstance(filter_query_raw, SignalBase) else None
    external_page_signal: Any = props.get("page") if isinstance(props.get("page"), SignalBase) else None
    external_sort_by_signal: Any = props.get("sort_by") if isinstance(props.get("sort_by"), SignalBase) else None
    external_sort_dir_signal: Any = (
        props.get("sort_direction") if isinstance(props.get("sort_direction"), SignalBase) else None
    )
    has_sort_by = props.get("sort_by") is not None
    has_sort_dir = props.get("sort_direction") is not None
    sort_is_controlled = has_sort_by or has_sort_dir
    page_is_controlled = external_page_signal is not None and callable(on_page_change)
    selected_signal: Any = props.get("selected_keys") if isinstance(props.get("selected_keys"), SignalBase) else None

    initial_filter = str(_unwrap(filter_query_raw, "") or "")
    internal_filter: Any = use_state("data-table-filter", lambda value=initial_filter: value)
    draft_filter: Any = use_state("data-table-filter-draft", lambda value=initial_filter: value)
    filter_input_ref = DomNodeRef()
    pending_debounce_cancel: list[Callable[[], None] | None] = [None]
    destroyed: list[bool] = [False]
    emitted_filters: list[str] = []
    max_emitted_filters = 32

    def _record_emitted_filter(value: str) -> None:
        """Append ``value`` to the bounded echo-back suppression queue."""
        emitted_filters.append(value)
        if len(emitted_filters) > max_emitted_filters:
            del emitted_filters[:-max_emitted_filters]

    internal_page: Any = None
    if external_page_signal is None:
        initial_page = _to_int(props.get("page"), 1)
        internal_page = use_state("data-table-page", lambda value=initial_page: value)
    page_source: Any = external_page_signal if external_page_signal is not None else internal_page
    internal_selection: Any = use_state("data-table-selection", lambda: _selection_set(props.get("selected_keys")))
    sort_key_state: Any = use_state("data-table-sort-key", lambda: None)
    sort_dir_state: Any = use_state("data-table-sort-dir", lambda: "none")

    def _is_manual_flag(name: str) -> bool:
        """Resolve an effective manual flag with ``manual`` as fallback."""
        specific = props.get(name)
        if specific is not None:
            return _to_bool(specific, False)
        return _to_bool(props.get("manual", False), False)

    def _is_manual_pagination() -> bool:
        """Return whether pagination slicing is delegated externally."""
        return _is_manual_flag("manual_pagination")

    def _is_manual_sorting() -> bool:
        """Return whether sorting is delegated externally."""
        return _is_manual_flag("manual_sorting")

    def _is_manual_filtering() -> bool:
        """Return whether filtering is delegated externally."""
        return _is_manual_flag("manual_filtering")

    def _effective_sort_key() -> Any:
        """Return the effective active sort column key."""
        if external_sort_by_signal is not None:
            return _unwrap(external_sort_by_signal, None)
        if has_sort_by:
            return props.get("sort_by")
        return sort_key_state.value

    def _effective_sort_dir() -> Literal["none", "ascending", "descending"]:
        """Return the effective active sort direction."""
        if external_sort_dir_signal is not None:
            return _normalize_sort_dir(_unwrap(external_sort_dir_signal, "none"))
        if has_sort_dir:
            return _normalize_sort_dir(props.get("sort_direction"))
        return _normalize_sort_dir(sort_dir_state.value)

    def _cancel_debounce() -> None:
        """Cancel any pending filter debounce timeout."""
        cancel = pending_debounce_cancel[0]
        pending_debounce_cancel[0] = None
        if cancel is not None:
            with contextlib.suppress(Exception):
                cancel()

    def _query_object() -> Any:
        """Return the duck-typed query result behind ``data``, if any."""
        candidate = _unwrap(data_raw, None)
        return candidate if _is_query_result(candidate) else None

    def _query_field(name: str, default: Any = None) -> Any:
        """Read one unwrapped field from the query result, if present."""
        query = _query_object()
        if query is None:
            return default
        return _unwrap(getattr(query, name, None), default)

    def _error_value() -> Any:
        """Return the current query error, or ``None``."""
        return _query_field("error", None)

    def _state_indicates_loading() -> bool:
        """Return whether the raw query state names a loading state."""
        if _query_object() is None:
            return False
        if _query_field("data", None) is not None:
            return False
        state_value = _query_field("state", None)
        if state_value is None:
            return False
        label = str(getattr(state_value, "name", state_value)).lower()
        return "load" in label

    def _is_loading() -> bool:
        """Return whether the loading view should render."""
        explicit = _to_bool(props.get("loading"), False)
        if explicit:
            return True
        if _query_object() is None:
            return False
        return bool(_query_field("is_loading", False)) or _state_indicates_loading()

    def _is_fetching() -> bool:
        """Return whether a background fetch is in flight."""
        if _to_bool(props.get("fetching"), False):
            return True
        return _query_object() is not None and bool(_query_field("is_fetching", False))

    def _is_stale() -> bool:
        """Return whether the displayed query data is stale."""
        return _query_object() is not None and bool(_query_field("is_stale", False))

    def _resolved_data() -> Any:
        """Return the rows value behind ``data`` or the query result."""
        query = _query_object()
        if query is not None:
            return _query_field("data", None)
        return _unwrap(data_raw, None)

    def _columns_now(
        rows: list[dict[str, Any]],
        raw_columns: Any,
        schema_columns: list[str] | None = None,
    ) -> list[ColumnConfig]:
        """Return explicit columns or the ordered union of schema and row keys."""
        if raw_columns is not None:
            if isinstance(raw_columns, (str, bytes)):
                raise TypeError("columns must be a sequence of ColumnConfig values")
            return [_as_column_config(column) for column in raw_columns]
        keys: dict[Any, None] = {}
        if schema_columns is not None:
            for col_name in schema_columns:
                keys.setdefault(col_name, None)
        for row in rows:
            for key in row:
                keys.setdefault(key, None)
        return [ColumnConfig(key=str(key)) for key in keys]

    def _effective_filter_query() -> str:
        """Return the effective filter query text."""
        if external_filter_signal is not None:
            return str(_unwrap(external_filter_signal, "") or "")
        return str(internal_filter.value or "")

    def _effective_page_size() -> int | None:
        """Return the positive page size, or ``None`` when unpaginated."""
        raw_size = _unwrap(props.get("page_size"), None)
        if raw_size is None:
            return None
        size = _to_int(raw_size, 0)
        return size if size > 0 else None

    def _raw_page() -> int:
        """Return the unclamped effective page number."""
        if external_page_signal is not None:
            return _to_int(external_page_signal, 1)
        return _to_int(internal_page.value, 1) if internal_page is not None else 1

    def _selectable_mode() -> str:
        """Return the normalized selection mode."""
        raw_mode = _unwrap(props.get("selectable"), None)
        if raw_mode is True:
            return "multiple"
        if raw_mode is False or raw_mode is None:
            return "none"
        if isinstance(raw_mode, str):
            mode = raw_mode.strip().lower()
            return mode if mode in ("single", "multiple") else "none"
        return "multiple" if raw_mode else "none"

    def _effective_selection() -> set[Any]:
        """Return the effective selected key set."""
        if selected_signal is not None:
            return _selection_set(selected_signal)
        return {_selection_key(key) for key in (internal_selection.value or set())}

    def _set_selection(new_selection: set[Any]) -> None:
        """Store ``new_selection`` in the internal and external holders."""
        normalized = {_selection_key(key) for key in new_selection}
        internal_selection.value = set(normalized)
        if selected_signal is not None:
            current = _unwrap(selected_signal, None)
            with contextlib.suppress(Exception):
                if isinstance(current, tuple):
                    selected_signal.value = tuple(normalized)
                elif isinstance(current, list):
                    selected_signal.value = list(normalized)
                elif isinstance(current, (set, frozenset)):
                    selected_signal.value = set(normalized)
                else:
                    selected_signal.value = set(normalized)

    def _notify_selection(new_selection: set[Any]) -> None:
        """Report a selection change through ``on_selection_change``."""
        if callable(on_selection_change):
            on_selection_change(list(new_selection))

    def _reset_selection() -> None:
        """Clear the selection, notifying only when it was non-empty."""
        if _effective_selection():
            _set_selection(set())
            _notify_selection(set())
        else:
            _set_selection(set())

    def _set_effective_page(new_page: int) -> None:
        """Write ``new_page`` to the effective page holder."""
        if external_page_signal is not None:
            with contextlib.suppress(Exception):
                external_page_signal.value = new_page
        elif internal_page is not None:
            internal_page.value = new_page

    def _on_external_filter_change() -> None:
        """Sync draft state or suppress echo-backs on external filter updates."""
        current_ext = str(_unwrap(external_filter_signal, "") or "")
        if current_ext in emitted_filters:
            emitted_filters.remove(current_ext)
            return
        emitted_filters.clear()
        _cancel_debounce()
        draft_filter.value = current_ext
        with contextlib.suppress(Exception):
            filter_input_ref.value = current_ext
        if not _is_manual_filtering() and not page_is_controlled:
            _set_effective_page(1)
        _reset_selection()

    row_checkbox_refs: dict[Any, DomNodeRef] = {}

    def _sync_row_checkbox_refs() -> None:
        """Sync every mounted row checkbox ``checked`` property with the selection."""
        selected = _effective_selection()
        current_keys: set[Any] | None = None
        with contextlib.suppress(Exception):
            current_keys = {_selection_key(item["key"]) for item in rows_computed.value}
        for ref_key in list(row_checkbox_refs):
            if current_keys is not None and ref_key not in current_keys:
                del row_checkbox_refs[ref_key]
                continue
            with contextlib.suppress(Exception):
                row_checkbox_refs[ref_key].checked = ref_key in selected

    consumers: list[Any] = []
    with contextlib.suppress(Exception):
        consumers.append(internal_selection.on_after_updating(lambda _v=None: _sync_row_checkbox_refs()))
    if selected_signal is not None:
        with contextlib.suppress(Exception):
            consumers.append(selected_signal.on_after_updating(lambda _v=None: _sync_row_checkbox_refs()))
    if page_source is not None:
        with contextlib.suppress(Exception):
            consumers.append(page_source.on_after_updating(lambda _v=None: _reset_selection()))
    if external_filter_signal is not None:
        with contextlib.suppress(Exception):
            consumers.append(external_filter_signal.on_after_updating(lambda _v=None: _on_external_filter_change()))

    def _destroy_consumers() -> None:
        """Destroy the signal subscriptions, timers, and caches held by this table."""
        destroyed[0] = True
        _cancel_debounce()
        _base_cache[0] = None
        last_columns[0] = None
        row_checkbox_refs.clear()
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)

    with contextlib.suppress(Exception):
        _register_before_destroy_chained(_destroy_consumers)

    def _filtered_sorted(rows: list[dict[str, Any]], columns: list[ColumnConfig]) -> list[dict[str, Any]]:
        """Return rows after applying local filtering and sorting when enabled."""
        if _is_manual_filtering():
            filtered = list(rows)
        else:
            query = _effective_filter_query().strip().lower()
            if query:
                filterable_keys = [column.key for column in columns if column.filterable]
                filtered = [
                    row
                    for row in rows
                    if any(
                        query in ("" if row.get(key) is None else str(row.get(key))).lower() for key in filterable_keys
                    )
                ]
            else:
                filtered = list(rows)
        if _is_manual_sorting():
            return filtered
        sort_key = _effective_sort_key()
        sort_dir = _effective_sort_dir()
        if sort_key is not None and sort_dir in ("ascending", "descending"):
            filtered = sorted(
                filtered,
                key=lambda row, key=sort_key: _sort_key_for_value(row.get(key)),
                reverse=sort_dir == "descending",
            )
        return filtered

    def _total_pages_for(row_count: int) -> int:
        """Return the page count for ``row_count`` rows or external ``total_rows``."""
        size = _effective_page_size()
        if size is None:
            return 1
        if _is_manual_pagination():
            raw_total = _unwrap(props.get("total_rows"), None)
            effective_count = row_count if raw_total is None else max(0, _to_int(raw_total, row_count))
        else:
            effective_count = row_count
        if effective_count <= 0:
            return 0
        return (effective_count + size - 1) // size

    def _clamped_page(row_count: int) -> int:
        """Return the effective page clamped to the filtered row count."""
        return max(1, min(max(1, _total_pages_for(row_count)), _raw_page()))

    last_columns: list[list[ColumnConfig] | None] = [None]
    col_sig_counter: list[int] = [0]

    def _same_col_sig(prev: Sequence[ColumnConfig] | None, curr: Sequence[ColumnConfig]) -> bool:
        """Return whether two column sequences share the exact same schema."""
        if prev is None or len(prev) != len(curr):
            return False
        return all(
            a.key == b.key
            and a.label == b.label
            and a.sortable == b.sortable
            and a.filterable == b.filterable
            and a.align == b.align
            and a.formatter is b.formatter
            for a, b in zip(prev, curr, strict=True)
        )

    def _current_col_sig_id(columns: list[ColumnConfig]) -> int:
        """Return a monotonic id that bumps when the column schema changes."""
        if not _same_col_sig(last_columns[0], columns):
            last_columns[0] = list(columns)
            col_sig_counter[0] += 1
        return col_sig_counter[0]

    def _page_items(filtered: list[dict[str, Any]], columns: list[ColumnConfig]) -> list[dict[str, Any]]:
        """Return the paginated display items carrying row identity."""
        selected = _effective_selection()
        size = _effective_page_size()
        manual_paging = _is_manual_pagination()
        if size is None or manual_paging:
            page_rows = filtered
            offset = 0
        else:
            page_number = _clamped_page(len(filtered))
            offset = (page_number - 1) * size
            page_rows = filtered[offset : offset + size]
        sig_id = _current_col_sig_id(columns)
        row_key = _unwrap(row_key_raw, None)
        items: list[dict[str, Any]] = []
        for position, row in enumerate(page_rows):
            global_index = position if manual_paging else offset + position
            key = _derive_row_key(row_key, row, global_index, arity=row_key_callable_arity)
            items.append(
                {
                    "row": row,
                    "key": key,
                    "repeat_key": f"{sig_id}:{type(key).__name__}:{key!r}",
                    "index": global_index,
                    "columns": columns,
                    "selected": key in selected,
                }
            )
        return items

    _base_cache: list[
        tuple[
            Any,
            tuple[Any, ...] | None,
            Any,
            tuple[Any, ...] | None,
            int | None,
            tuple[list[dict[str, Any]], list[ColumnConfig]],
        ]
        | None
    ] = [None]

    def _seq_snapshot(value: Any) -> tuple[Any, ...] | None:
        """Return a strong-reference tuple snapshot of a plain sequence value."""
        if (
            not is_scientific_tabular(value)
            and isinstance(value, Sequence)
            and not isinstance(value, (str, bytes, bytearray, memoryview, Mapping))
        ):
            return tuple(value)
        return None

    def _same_ref_and_items(
        value: Any,
        cached_obj: Any,
        cached_items: tuple[Any, ...] | None,
    ) -> bool:
        """Return whether ``value`` keeps the exact cached identity and elements."""
        if value is not cached_obj:
            return False
        if cached_items is None:
            return True
        if (
            is_scientific_tabular(value)
            or not isinstance(value, Sequence)
            or isinstance(value, (str, bytes, bytearray, memoryview, Mapping))
        ):
            return False
        return len(value) == len(cached_items) and all(a is b for a, b in zip(value, cached_items, strict=True))

    def _rows_and_columns() -> tuple[list[dict[str, Any]], list[ColumnConfig]]:
        """Normalize rows and resolve columns once per source change."""
        data_value = _resolved_data()
        raw_columns = _unwrap(columns_raw, None)
        max_rows = validate_max_rows(_unwrap(max_rows_raw, None))
        cached = _base_cache[0]
        if (
            cached is not None
            and _same_ref_and_items(data_value, cached[0], cached[1])
            and _same_ref_and_items(raw_columns, cached[2], cached[3])
            and cached[4] == max_rows
        ):
            return cached[5]
        normalized = normalize_tabular(data_value, max_rows=max_rows)
        result = (normalized.rows, _columns_now(normalized.rows, raw_columns, normalized.columns))
        _base_cache[0] = (
            data_value,
            _seq_snapshot(data_value),
            raw_columns,
            _seq_snapshot(raw_columns),
            max_rows,
            result,
        )
        return result

    def _derived_filtered() -> list[dict[str, Any]]:
        """Return filtered and sorted rows derived from the shared base."""
        rows, columns = _rows_and_columns()
        return _filtered_sorted(rows, columns)

    columns_computed = use_computed(lambda: _rows_and_columns()[1])
    filtered_computed = use_computed(_derived_filtered)

    def _page_rows() -> list[dict[str, Any]]:
        """Return paginated display items derived from the shared base."""
        return _page_items(filtered_computed.value, columns_computed.value)

    rows_computed = use_computed(_page_rows)

    def _rows_by_key() -> dict[Any, dict[str, Any]]:
        """Build the first-wins key-to-row map for the current page."""
        by_key: dict[Any, dict[str, Any]] = {}
        for item in rows_computed.value:
            by_key.setdefault(_selection_key(item["key"]), item["row"])
        return by_key

    rows_by_key_computed = use_computed(_rows_by_key)
    total_pages_computed = use_computed(lambda: _total_pages_for(len(filtered_computed.value)))

    def _aria_sort_for(column: ColumnConfig) -> str:
        """Return the ``aria-sort`` value for one header column."""
        if _effective_sort_key() != column.key:
            return "none"
        direction = _effective_sort_dir()
        return direction if direction in ("ascending", "descending") else "none"

    def _cycle_sort(column: ColumnConfig) -> None:
        """Advance the sort cycle for ``column`` from effective sort state."""
        if not _to_bool(props.get("sortable", True), True) or not column.sortable:
            return
        cur_key = _effective_sort_key()
        cur_dir = _effective_sort_dir()
        next_key: str | None
        next_dir: Literal["none", "ascending", "descending"]
        if cur_key != column.key or cur_dir not in ("ascending", "descending"):
            next_key = column.key
            next_dir = "ascending"
        elif cur_dir == "ascending":
            next_key = column.key
            next_dir = "descending"
        else:
            next_key = None
            next_dir = "none"
        if callable(on_sort_change) and (sort_is_controlled or _is_manual_sorting()):
            on_sort_change(next_key, next_dir)
            return
        if sort_is_controlled:
            if external_sort_by_signal is not None:
                with contextlib.suppress(Exception):
                    external_sort_by_signal.value = next_key
            else:
                sort_key_state.value = next_key
            if external_sort_dir_signal is not None:
                with contextlib.suppress(Exception):
                    external_sort_dir_signal.value = next_dir
            else:
                sort_dir_state.value = next_dir
            return
        sort_key_state.value = next_key
        sort_dir_state.value = next_dir
        if callable(on_sort_change):
            on_sort_change(next_key, next_dir)

    def _apply_selection(key: Any, desired: bool) -> None:
        """Apply a desired selected state for one row key."""
        mode = _selectable_mode()
        if mode == "none":
            return
        selection_key = _selection_key(key)
        current = _effective_selection()
        new_selection = set(current)
        if desired:
            if mode == "single":
                new_selection = {selection_key}
            else:
                new_selection.add(selection_key)
        else:
            new_selection.discard(selection_key)
        if new_selection == current:
            return
        _set_selection(new_selection)
        _notify_selection(new_selection)

    def _on_row_toggle(event_obj: Any, key: Any) -> None:
        """Toggle one row from its checkbox ``change`` event."""
        checked = _event_checked_value(event_obj)
        desired = _selection_key(key) not in _effective_selection() if checked is None else checked
        _apply_selection(key, desired)
        target = _event_target(event_obj)
        if target is not None:
            with contextlib.suppress(Exception):
                target.checked = desired

    def _commit_filter(new_query: str) -> None:
        """Commit a filter query respecting manual/controlled delegation."""
        if destroyed[0]:
            return
        if _is_manual_filtering() and callable(on_filter_change):
            if external_filter_signal is not None:
                _record_emitted_filter(new_query)
            else:
                internal_filter.value = new_query
            if external_page_signal is None and internal_page is not None:
                internal_page.value = 1
            _reset_selection()
            on_filter_change(new_query)
            return
        if external_filter_signal is not None and callable(on_filter_change):
            _record_emitted_filter(new_query)
            if not page_is_controlled:
                _set_effective_page(1)
            _reset_selection()
            on_filter_change(new_query)
            return
        if external_filter_signal is not None:
            _record_emitted_filter(new_query)
            try:
                external_filter_signal.value = new_query
            except Exception:
                if emitted_filters and emitted_filters[-1] == new_query:
                    emitted_filters.pop()
                return
            if not page_is_controlled:
                _set_effective_page(1)
            _reset_selection()
            return
        internal_filter.value = new_query
        if not page_is_controlled:
            _set_effective_page(1)
        _reset_selection()
        if callable(on_filter_change):
            on_filter_change(new_query)

    def _apply_filter_from_event(event_obj: Any) -> None:
        """Update draft filter text and commit immediately or after debounce."""
        new_query = _event_text_value(event_obj)
        if new_query == str(draft_filter.value or ""):
            return
        draft_filter.value = new_query
        _cancel_debounce()
        if new_query == _effective_filter_query() and not emitted_filters:
            return
        if debounce_ms > 0:
            port: Any = None
            with contextlib.suppress(Exception):
                port = inject(TRANSITION_PORT_KEY, default=None)
            if port is None:
                port = setup_transition_port
            if port is not None and getattr(port, "enabled", False):

                def _fire(target_query: str = new_query) -> None:
                    """Fire the debounced filter commit."""
                    pending_debounce_cancel[0] = None
                    if not destroyed[0]:
                        _commit_filter(target_query)

                pending_debounce_cancel[0] = port.schedule_timeout(_fire, float(debounce_ms))
                return
        _commit_filter(new_query)

    def _on_footer_page_change(new_page: int) -> None:
        """Handle footer pagination navigation without pre-writing controlled signals."""
        if page_is_controlled and callable(on_page_change):
            on_page_change(new_page)
            return
        if external_page_signal is not None:
            _set_effective_page(new_page)
            _reset_selection()
            return
        _set_effective_page(new_page)
        _reset_selection()
        if callable(on_page_change):
            on_page_change(new_page)

    def _schedule_refetch() -> None:
        """Schedule the query ``refetch()`` coroutine on the async scheduler."""
        query = _query_object()
        if query is None:
            return
        refetch = getattr(query, "refetch", None)
        if not callable(refetch):
            return

        async def _run() -> None:
            """Await the refetch, swallowing every failure."""
            with contextlib.suppress(Exception):
                result = refetch()
                if inspect.isawaitable(result):
                    await result

        coro = _run()
        try:
            scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
        except Exception:
            with contextlib.suppress(Exception):
                coro.close()
            return
        if scheduler is None:
            with contextlib.suppress(Exception):
                coro.close()
            return
        try:
            scheduler.schedule(coro)
        except Exception:
            with contextlib.suppress(Exception):
                coro.close()

    def _on_export(_event_obj: Any = None) -> None:
        """Invoke ``on_export`` or export filtered and sorted rows as RFC 4180 CSV."""
        if callable(on_export_cb):
            on_export_cb()
            return
        columns = columns_computed.value
        rows = filtered_computed.value
        filename = str(_unwrap(props.get("export_filename"), "") or "data.csv")
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\r\n")
        writer.writerow([column.key for column in columns])
        for row in rows:
            writer.writerow([row.get(column.key) for column in columns])
        download_text(buffer.getvalue(), filename, mime_type="text/csv;charset=utf-8")

    def _message_text(prop_name: str, default: str) -> str:
        """Return the effective text for a message prop."""
        return str(_unwrap(props.get(prop_name), "") or default)

    def _make_loading() -> Any:
        """Build the loading status view."""
        return create_element(
            "div",
            {
                "role": "status",
                "data-state": "loading",
                "class": cls_attr(_LOADING_CLASS, props.get("cls_loading", None)),
            },
            use_computed(lambda: _message_text("loading_message", "Loading…")),
        )

    def _make_error() -> Any:
        """Build the error view with its Retry action."""

        def _error_text() -> str:
            """Compose the error message from the query error."""
            error = _error_value()
            detail = str(error) if error is not None else "An error occurred"
            return f"Error: {detail}"

        retry_button = create_element(
            "button",
            {
                "type": "button",
                "class": cls_attr(_RETRY_CLASS, any_props.get("retry_cls")),
                event("click"): lambda _ev: _schedule_refetch(),
            },
            "Retry",
        )
        return create_element(
            "div",
            {
                "role": "alert",
                "data-state": "error",
                "class": cls_attr(_ERROR_CLASS, props.get("cls_error", None)),
            },
            create_element("span", {}, use_computed(_error_text)),
            retry_button,
        )

    def _make_empty_header_table() -> Any:
        """Build a header-only table preserving zero-row column schemas."""
        return create_element(
            "table",
            {"class": cls_attr(_TABLE_CLASS, props.get("cls_table", None))},
            create_element(
                "thead",
                {"class": cls_attr(_THEAD_CLASS, props.get("cls_thead", None))},
                create_element("tr", {}, repeat(columns_computed, _make_header_cell)),
            ),
        )

    def _make_empty() -> Any:
        """Build the empty-results view, retaining headers when schema columns exist."""
        empty_message = create_element(
            "div",
            {
                "data-state": "empty",
                "class": cls_attr(_EMPTY_CLASS, props.get("cls_empty", None)),
            },
            use_computed(lambda: _message_text("empty_message", "No data available")),
        )
        return create_element(
            "div",
            {},
            switch({"case": has_columns_computed, "generator": _make_empty_header_table}),
            empty_message,
        )

    def _make_header_cell(column: ColumnConfig) -> Any:
        """Build one ``th`` header cell for ``column``."""
        label = column.label or column.key
        sortable_enabled = _to_bool(props.get("sortable", True), True) and column.sortable
        header_attrs: dict[str, Any] = {
            "scope": "col",
            "data-align": column.align,
            "class": cls_attr(_HEADER_CLASS, props.get("cls_header", None)),
        }
        if sortable_enabled:
            header_attrs["aria-sort"] = use_computed(lambda col=column: _aria_sort_for(col))
        if sortable_enabled:

            def _indicator(col: ColumnConfig = column) -> str:
                """Return the sort-direction indicator glyph."""
                direction = _aria_sort_for(col)
                if direction == "ascending":
                    return " ↑"
                if direction == "descending":
                    return " ↓"
                return ""

            sort_button = create_element(
                "button",
                {
                    "type": "button",
                    "aria-label": f"Sort by {label}",
                    "class": cls_attr(f"{_HEADER_CLASS}-button", any_props.get("header_button_cls")),
                    event("click"): lambda _ev, col=column: _cycle_sort(col),
                },
                label,
                create_element("span", {"aria-hidden": "true"}, use_computed(_indicator)),
            )
            return create_element("th", header_attrs, sort_button)
        return create_element("th", header_attrs, label)

    def _current_cell_text(item_key: Any, column: ColumnConfig, fallback_row: dict[str, Any]) -> str:
        """Return the current formatted cell text for ``item_key`` and ``column``."""
        row = rows_by_key_computed.value.get(_selection_key(item_key))
        if row is not None:
            return _format_cell(row.get(column.key), column)
        return _format_cell(fallback_row.get(column.key), column)

    def _make_row(item: dict[str, Any], _key: Any) -> Any:
        """Build one body ``tr`` for a paginated display item."""
        row: dict[str, Any] = item["row"]
        key = item["key"]
        columns: list[ColumnConfig] = item["columns"]
        mode = _selectable_mode()
        row_attrs: dict[str, Any] = {"class": cls_attr(_ROW_CLASS, props.get("cls_row", None))}
        if mode != "none":
            row_attrs["data-selected"] = use_computed(
                lambda item_key=key: "true" if item_key in _effective_selection() else "false"
            )
        children: list[Any] = []
        checkbox: Any = None
        if mode != "none":
            checkbox_ref = DomNodeRef()
            row_checkbox_refs[_selection_key(key)] = checkbox_ref
            checkbox_attrs: dict[str, Any] = {
                noderef: checkbox_ref,
                "type": "checkbox",
                "aria-label": "Select row",
                "checked": use_computed(lambda item_key=key: item_key in _effective_selection()),
                "aria-checked": use_computed(
                    lambda item_key=key: "true" if item_key in _effective_selection() else "false"
                ),
                event("change"): lambda ev, item_key=key: _on_row_toggle(ev, item_key),
            }
            checkbox = create_element("input", checkbox_attrs)
        for position, column in enumerate(columns):
            cell_attrs: dict[str, Any] = {
                "data-align": column.align,
                "class": cls_attr(_CELL_CLASS, props.get("cls_cell", None)),
            }
            cell_children: list[Any] = []
            if position == 0 and checkbox is not None:
                cell_children.append(checkbox)
            cell_children.append(
                use_computed(lambda col=column, item_key=key, fallback=row: _current_cell_text(item_key, col, fallback))
            )
            children.append(create_element("td", cell_attrs, *cell_children))
        if not columns and checkbox is not None:
            children.append(
                create_element(
                    "td",
                    {"class": cls_attr(_CELL_CLASS, props.get("cls_cell", None))},
                    checkbox,
                )
            )
        return create_element("tr", row_attrs, *children)

    def _make_table() -> Any:
        """Build the table element with header and body repeats."""
        header_children: list[Any] = []
        header_children.append(repeat(columns_computed, _make_header_cell))
        thead = create_element(
            "thead",
            {"class": cls_attr(_THEAD_CLASS, props.get("cls_thead", None))},
            create_element("tr", {}, *header_children),
        )
        tbody = create_element(
            "tbody",
            {"class": cls_attr(_TBODY_CLASS, props.get("cls_tbody", None))},
            repeat(rows_computed, _make_row, key=lambda item: str(item["repeat_key"])),
        )
        return create_element(
            "table",
            {"class": cls_attr(_TABLE_CLASS, props.get("cls_table", None))},
            thead,
            tbody,
        )

    loading_case = use_computed(lambda: _is_loading())
    error_case = use_computed(lambda: _error_value() is not None)
    empty_case = use_computed(
        lambda: not _is_loading() and _error_value() is None and len(filtered_computed.value) == 0
    )
    has_columns_computed = use_computed(lambda: len(columns_computed.value) > 0)
    fetching_case = use_computed(lambda: _is_fetching())
    stale_case = use_computed(lambda: _is_stale())
    aria_busy_computed = use_computed(lambda: "true" if (_is_loading() or _is_fetching()) else False)
    data_fetching_computed = use_computed(lambda: "true" if _is_fetching() else False)
    data_stale_computed = use_computed(lambda: "true" if _is_stale() else False)
    draft_filter_computed = use_computed(lambda: str(draft_filter.value or ""))
    pagination_page_computed: Any = use_computed(lambda: _raw_page()) if page_is_controlled else None
    consumers.extend(
        (
            columns_computed,
            filtered_computed,
            rows_computed,
            rows_by_key_computed,
            total_pages_computed,
            loading_case,
            error_case,
            empty_case,
            has_columns_computed,
            fetching_case,
            stale_case,
            aria_busy_computed,
            data_fetching_computed,
            data_stale_computed,
            draft_filter_computed,
        )
    )
    if pagination_page_computed is not None:
        consumers.append(pagination_page_computed)

    def _make_updating_status() -> Any:
        """Build the background-fetch status indicator."""
        return create_element(
            "span",
            {"role": "status", "class": cls_attr(_STATUS_CLASS, any_props.get("status_cls"))},
            "Updating…",
        )

    def _make_stale_status() -> Any:
        """Build the stale-data status indicator."""
        return create_element(
            "span",
            {"role": "status", "class": cls_attr(_STATUS_CLASS, any_props.get("status_cls"))},
            "Stale data",
        )

    root_children: list[Any] = []

    if _to_bool(props.get("filterable", False)) or _to_bool(props.get("exportable", False)):
        toolbar_children: list[Any] = []
        if _to_bool(props.get("filterable", False)):
            filter_attrs: dict[str, Any] = {
                noderef: filter_input_ref,
                "type": "search",
                "name": "filter",
                "aria-label": "Filter rows",
                "placeholder": "Filter",
                "value": draft_filter_computed,
                "class": cls_attr(_FILTER_CLASS, any_props.get("filter_cls")),
                event("input"): lambda ev: _apply_filter_from_event(ev),
                event("change"): lambda ev: _apply_filter_from_event(ev),
            }
            toolbar_children.append(create_element("input", filter_attrs))
        if _to_bool(props.get("exportable", False)):
            export_attrs: dict[str, Any] = {
                "type": "button",
                "class": cls_attr(_EXPORT_CLASS, any_props.get("export_cls")),
                event("click"): lambda ev: _on_export(ev),
            }
            toolbar_children.append(create_element("button", export_attrs, "Export"))
        root_children.append(
            create_element(
                "div",
                {"class": cls_attr(_TOOLBAR_CLASS, props.get("cls_toolbar", None))},
                *toolbar_children,
            )
        )

    root_children.append(switch({"case": fetching_case, "generator": _make_updating_status}))
    root_children.append(switch({"case": stale_case, "generator": _make_stale_status}))
    root_children.append(
        switch(
            {"case": loading_case, "generator": _make_loading},
            {"case": error_case, "generator": _make_error},
            {"case": empty_case, "generator": _make_empty},
            default=_make_table,
        )
    )

    if _unwrap(props.get("page_size"), None) is not None:
        pagination_props: dict[str, Any] = {
            "page": pagination_page_computed if pagination_page_computed is not None else page_source,
            "total_pages": total_pages_computed,
            "on_page_change": _on_footer_page_change,
        }
        pagination_key_map = {
            "cls": "pagination_cls",
            "cls_list": "pagination_cls_list",
            "cls_item": "pagination_cls_item",
            "cls_button": "pagination_cls_button",
            "cls_prev": "pagination_cls_prev",
            "cls_next": "pagination_cls_next",
            "cls_ellipsis": "pagination_cls_ellipsis",
        }
        for pagination_prop, internal_key in pagination_key_map.items():
            if any_props.get(internal_key) is not None:
                pagination_props[pagination_prop] = any_props[internal_key]
        footer = create_element(
            "div",
            {"class": cls_attr(_FOOTER_CLASS, props.get("cls_footer", None))},
            HeadlessPagination(cast("Any", pagination_props)),
        )
        root_children.append(footer)

    root_attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "aria-busy": aria_busy_computed,
        "data-fetching": data_fetching_computed,
        "data-stale": data_stale_computed,
    }
    return create_element("div", root_attrs, *root_children)
