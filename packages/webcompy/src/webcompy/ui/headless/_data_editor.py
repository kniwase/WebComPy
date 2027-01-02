"""Headless DataEditor component for inline editing of tabular rows."""

from __future__ import annotations

import asyncio
import contextlib
import copy
import dataclasses
import inspect
import math
import sys
import warnings
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal, TypedDict

from webcompy.aio._aio import _aio_run_task
from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained, on_after_rendering, on_mounted
from webcompy.di import inject
from webcompy.elements import ClassValue, repeat, switch
from webcompy.elements._bind import is_bind_target
from webcompy.elements.raw import create_element, event, noderef
from webcompy.elements.types._refference import DomNodeRef
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._adapters import normalize_tabular, validate_max_rows
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._data_table import ColumnConfig
from webcompy.ui.headless._select import SelectOption

__all__ = ["DataEditor", "DataEditorProps", "EditorColumnConfig"]


class EditorColumnConfig(TypedDict, total=False):
    """Column configuration for one editable ``DataEditor`` column.

    Attributes:
        key: Row mapping key identifying the column values.
        label: Header label shown for the column, or ``None`` to fall
            back to ``key``.
        sortable: Whether the column values participate in sorting.
        filterable: Whether the column values participate in filtering.
        formatter: Optional callable formatting a cell value for
            display.
        align: Horizontal alignment of the column cells.
        editable: Whether cells in the column may be edited. Omitted
            values default to ``True`` at runtime.
        editor_type: Inline editor kind for the column: ``"text"``,
            ``"number"``, ``"bool"``, or ``"select"``. Omitted values
            default to ``"text"`` at runtime.
        options: Choices for a ``"select"`` column, as option mappings
            or bare label strings.
        default_value: Initial value used for cells in newly added
            rows. The presence of this key distinguishes an explicit
            ``None`` default from an omitted default.

    """

    key: str
    label: str | None
    sortable: bool
    filterable: bool
    formatter: Callable[[Any], str] | None
    align: Literal["left", "center", "right"]
    editable: bool
    editor_type: Literal["text", "number", "bool", "select"]
    options: Sequence[SelectOption | str]
    default_value: Any


class DataEditorProps(TypedDict, total=False):
    """Props accepted by the headless ``DataEditor`` component."""

    field: Field[Any]
    value: Any
    columns: Sequence[EditorColumnConfig | ColumnConfig] | None
    max_rows: int | None
    on_change: Callable[[list[dict[str, Any]]], None]
    on_diff: Callable[[dict[str, Any]], None]
    row_key: str | Callable[[dict[str, Any]], Any] | None
    num_rows: Literal["fixed", "dynamic"]
    reset_token: SignalBase[Any] | None
    cls: ClassValue
    cls_table: ClassValue
    cls_row: ClassValue
    cls_cell: ClassValue
    cls_actions: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-data-editor"
_TABLE_CLASS = "webcompy-headless-data-editor-table"
_HEADER_CLASS = "webcompy-headless-data-editor-header"
_ROW_CLASS = "webcompy-headless-data-editor-row"
_CELL_CLASS = "webcompy-headless-data-editor-cell"
_INPUT_CLASS = "webcompy-headless-data-editor-input"
_ACTIONS_CLASS = "webcompy-headless-data-editor-actions"
_ADD_CLASS = "webcompy-headless-data-editor-add"
_DELETE_CLASS = "webcompy-headless-data-editor-delete"
_RETRY_CLASS = "webcompy-headless-data-editor-retry"
_EMPTY_CLASS = "webcompy-headless-data-editor-empty"
_LOADING_CLASS = "webcompy-headless-data-editor-loading"
_ERROR_CLASS = "webcompy-headless-data-editor-error"

_BINARY_TYPES = (str, bytes, bytearray, memoryview)
_QUERY_SIGNAL_NAMES = ("data", "error", "state", "is_loading", "is_fetching", "is_stale")
_EDITOR_TYPES = ("text", "number", "bool", "select")


def _is_query_result(candidate: Any) -> bool:
    """Return whether ``candidate`` is a reactive query result at runtime.

    The data-layer type is imported only for type checking. Runtime
    detection first consults the already loaded ``webcompy.data`` module
    and otherwise requires the six reactive state signals plus a
    callable ``refetch`` structurally, without importing that module.

    Args:
        candidate: Value to inspect.

    Returns:
        ``True`` when ``candidate`` is a query result.

    """
    if candidate is None or isinstance(candidate, (*_BINARY_TYPES, Mapping, Sequence, SignalBase)):
        return False
    data_module = sys.modules.get("webcompy.data")
    if data_module is not None:
        query_type = getattr(data_module, "QueryResult", None)
        if query_type is not None and isinstance(candidate, query_type):
            return True
    for name in _QUERY_SIGNAL_NAMES:
        if not isinstance(getattr(candidate, name, None), SignalBase):
            return False
    return callable(getattr(candidate, "refetch", None))


def _keys_equal(left: Any, right: Any) -> bool:
    """Return whether two pinned row keys denote the same row.

    Args:
        left: First row key.
        right: Second row key.

    Returns:
        ``True`` when the keys are identical or equal with the same type.

    """
    if left is right:
        return True
    return type(left) is type(right) and bool(left == right)


def _key_index(keys: Sequence[Any], key: Any) -> int:
    """Return the position of ``key`` in ``keys`` or ``-1``.

    Args:
        keys: Pinned row keys to search.
        key: Row key to locate.

    Returns:
        The matching index, or ``-1`` when absent.

    """
    for index, candidate in enumerate(keys):
        if _keys_equal(candidate, key):
            return index
    return -1


def _copy_value(value: Any) -> Any:
    """Return a shallow copy of a mutable cell value.

    Args:
        value: Cell value to copy.

    Returns:
        A shallow copy for mappings, lists, and sets; the value itself
        otherwise.

    """
    if isinstance(value, dict):
        return dict(value)
    if isinstance(value, list):
        return list(value)
    if isinstance(value, set):
        return set(value)
    return value


def _copy_rows(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Return fresh shallow copies of normalized rows.

    Args:
        rows: Normalized row mappings.

    Returns:
        A new list of new row mappings sharing nested values.

    """
    return [dict(row) for row in rows]


def _values_differ(left: Any, right: Any) -> bool:
    """Return whether two cell values differ for diff tracking.

    Args:
        left: First cell value.
        right: Second cell value.

    Returns:
        ``True`` when the values differ in type or equality.

    """
    if type(left) is not type(right):
        return True
    try:
        return bool(left != right)
    except Exception:
        return left is not right


def _normalize_row(row: Any) -> dict[str, Any]:
    """Normalize one row into a plain mapping using shallow extraction.

    Args:
        row: Mapping, dataclass instance, or object with ``to_dict``.

    Returns:
        The row as a plain ``dict`` sharing nested values by reference.

    Raises:
        TypeError: When the row has none of the supported shapes, or a
            ``to_dict`` result is not a mapping.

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
    """Validate and normalize a resolved data value into row mappings.

    Delegates validation (raising ``TypeError`` for invalid shapes and
    ``ValueError`` for mismatched column lengths or unsupported array
    dimensionality) to ``normalize_tabular``.

    Args:
        data_value: ``None``, a duck-typed scientific table, or a sequence of
            supported row shapes.

    Returns:
        Normalized row mappings, empty when ``data_value`` is ``None``.

    """
    return normalize_tabular(data_value).rows


def _infer_columns(
    rows: Sequence[Mapping[str, Any]],
    schema_columns: Sequence[str] | None = None,
) -> list[dict[str, Any]]:
    """Return editable text columns for the union of schema and row keys.

    Args:
        rows: Normalized row mappings.
        schema_columns: Optional ordered schema column names preserved from
            columnar sources.

    Returns:
        One editable ``"text"`` column per key, in first-seen insertion
        order.

    """
    keys: dict[Any, None] = {}
    if schema_columns is not None:
        for col_name in schema_columns:
            keys.setdefault(str(col_name), None)
    for row in rows:
        for key in row:
            keys.setdefault(key, None)
    return [{"key": str(key), "editable": True, "editor_type": "text"} for key in keys]


def _normalize_select_options(raw_options: Any) -> list[dict[str, Any]]:
    """Validate and normalize ``select`` column options.

    Args:
        raw_options: Sequence of option mappings or bare label strings.

    Returns:
        Normalized options, each with ``value`` and ``label`` entries;
        a missing ``value`` defaults to ``""`` and an absent or empty
        ``label`` falls back to the value.

    Raises:
        ValueError: When options are missing, empty, a bare string or
            binary value, or not a sequence.
        TypeError: When an option entry is neither a mapping nor a
            string.

    """
    if (
        raw_options is None
        or isinstance(raw_options, _BINARY_TYPES)
        or not isinstance(raw_options, Sequence)
        or len(raw_options) == 0
    ):
        raise ValueError("'select' columns require a non-empty options sequence")
    normalized: list[dict[str, Any]] = []
    for entry in raw_options:
        if isinstance(entry, str):
            normalized.append({"value": entry, "label": entry})
        elif isinstance(entry, Mapping):
            value = entry.get("value", "")
            label = entry.get("label") or value
            normalized.append({"value": value, "label": label})
        else:
            raise TypeError(f"select option entries must be mappings or strings, got {type(entry).__name__}")
    return normalized


def _validate_columns(raw_columns: Any) -> list[dict[str, Any]]:
    """Validate explicit columns and coerce them to plain mappings.

    Args:
        raw_columns: Explicit column sequence of mappings or
            ``ColumnConfig`` dataclass instances.

    Returns:
        Normalized column mappings with runtime defaults applied.

    Raises:
        TypeError: When columns are not a sequence of mappings or
            ``ColumnConfig`` instances, or a select option entry is
            invalid.
        ValueError: When an editor type or select options are invalid.

    """
    if isinstance(raw_columns, _BINARY_TYPES) or not isinstance(raw_columns, Sequence):
        raise TypeError("columns must be a sequence of column configurations")
    validated: list[dict[str, Any]] = []
    for entry in raw_columns:
        if isinstance(entry, ColumnConfig):
            column: dict[str, Any] = {
                "key": entry.key,
                "label": entry.label,
                "sortable": entry.sortable,
                "filterable": entry.filterable,
                "formatter": entry.formatter,
                "align": entry.align,
                "editable": True,
                "editor_type": "text",
            }
        elif isinstance(entry, Mapping):
            column = dict(entry)
        else:
            raise TypeError(f"column entries must be mappings or ColumnConfig values, got {type(entry).__name__}")
        key = column.get("key")
        column["key"] = "" if key is None else str(key)
        editor_type = column.get("editor_type", "text")
        if editor_type not in _EDITOR_TYPES:
            raise ValueError(f"unsupported editor_type {editor_type!r}")
        column["editor_type"] = editor_type
        if "editable" not in column:
            column["editable"] = True
        if editor_type == "select":
            if "options" not in column:
                raise ValueError("'select' columns require options")
            column["options"] = _normalize_select_options(column["options"])
        validated.append(column)
    return validated


def _extract_row_keys(rows: Sequence[Mapping[str, Any]], row_key: Any) -> list[Any]:
    """Extract and validate the pinned identity key of every row.

    Args:
        rows: Normalized row mappings.
        row_key: ``None`` for positional keys, a column name, or a
            callable deriving a key from a row mapping copy.

    Returns:
        Hashable row keys aligned with ``rows``.

    Raises:
        ValueError: On duplicate, missing, ``None``, or unhashable keys,
            or when a callable key derivation fails.

    """
    if row_key is None:
        return list(range(len(rows)))
    keys: list[Any] = []
    for row in rows:
        if isinstance(row_key, str):
            if row_key not in row:
                raise ValueError(f"row is missing row_key column {row_key!r}")
            value = row[row_key]
        else:
            try:
                value = row_key(dict(row))
            except (KeyError, AttributeError, TypeError) as err:
                raise ValueError(f"row_key callable failed: {err!r}") from err
        if value is None:
            raise ValueError("row_key values must not be None")
        try:
            hash(value)
        except TypeError as err:
            raise ValueError("row_key values must be hashable") from err
        if _key_index(keys, value) >= 0:
            raise ValueError(f"duplicate row_key value {value!r}")
        keys.append(value)
    return keys


def _is_invalid_raw_shape(raw: Any) -> bool:
    """Return whether a raw data value cannot be a row sequence.

    Args:
        raw: Raw resolved data value.

    Returns:
        ``True`` for bare strings, binary values, mappings, and
        non-sequences (``None`` excluded).

    """
    if raw is None:
        return False
    if isinstance(raw, (*_BINARY_TYPES, Mapping)):
        return True
    return not isinstance(raw, Sequence)


def _display_text(value: Any, formatter: Any = None) -> str:
    """Return the display text for a cell value.

    Args:
        value: Raw cell value.
        formatter: Optional display formatter callable.

    Returns:
        The display text; ``None`` renders empty and booleans render as
        ``"true"`` or ``"false"``.

    """
    if callable(formatter):
        formatted = formatter(value)
        return "" if formatted is None else str(formatted)
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _event_target(ev: Any) -> Any:
    """Return the DOM target carried by an event.

    Args:
        ev: DOM event, event mapping, or ``None``.

    Returns:
        The event target, or ``None`` when unavailable.

    """
    if isinstance(ev, dict):
        return ev.get("target")
    return getattr(ev, "target", None)


def _event_raw(ev: Any) -> Any:
    """Read the raw typed value from an event target.

    Args:
        ev: DOM event or event mapping carrying the input target.

    Returns:
        The target ``value``, falling back to its ``value`` attribute.

    """
    target = _event_target(ev)
    if target is None:
        return None
    raw = getattr(target, "value", None)
    if raw is None:
        getter = getattr(target, "getAttribute", None)
        if callable(getter):
            with contextlib.suppress(Exception):
                raw = getter("value")
    return raw


def _event_checked(ev: Any, fallback: bool) -> bool:
    """Read the checked state from a checkbox event target.

    Args:
        ev: DOM event or event mapping carrying the checkbox target.
        fallback: Current checked state used when the target carries
            no boolean ``checked`` value.

    Returns:
        The new checked state, toggled from ``fallback`` when unknown.

    """
    target = _event_target(ev)
    raw = getattr(target, "checked", None) if target is not None else None
    if isinstance(raw, bool):
        return raw
    if raw is not None:
        return bool(raw)
    return not fallback


def _number_mode(reference: Any, column: Mapping[str, Any]) -> str:
    """Return the numeric parse mode for a number cell.

    Args:
        reference: Non-``None`` baseline or added-row initial value, or
            ``None`` when the cell has no such value.
        column: Column configuration possibly carrying ``default_value``.

    Returns:
        ``"int"`` when the reference (or its fallback default) is a
        non-``bool`` ``int``; otherwise ``"float"``.

    """
    if isinstance(reference, int) and not isinstance(reference, bool):
        return "int"
    if isinstance(reference, float):
        return "float"
    if "default_value" in column:
        default = column["default_value"]
        if isinstance(default, int) and not isinstance(default, bool):
            return "int"
        if isinstance(default, float):
            return "float"
    return "float"


def _parse_number(raw: Any, reference: Any, column: Mapping[str, Any]) -> tuple[bool, Any]:
    """Parse a number cell edit, rejecting booleans and non-finite values.

    Args:
        raw: Raw typed value from the input event.
        reference: Baseline or added-row initial value used to choose
            between integer and float parsing.
        column: Column configuration possibly carrying ``default_value``.

    Returns:
        A ``(valid, value)`` pair; ``value`` is ``None`` when invalid.

    """
    if isinstance(raw, bool):
        return False, None
    if isinstance(raw, (int, float)):
        if isinstance(raw, float) and not math.isfinite(raw):
            return False, None
        return True, raw
    if not isinstance(raw, str):
        return False, None
    if any(marker in raw for marker in (".", "e", "E")):
        try:
            parsed_float = float(raw)
        except (TypeError, ValueError):
            return False, None
        if not math.isfinite(parsed_float):
            return False, None
        return True, parsed_float
    if _number_mode(reference, column) == "int":
        try:
            return True, int(raw)
        except (TypeError, ValueError):
            return False, None
    try:
        parsed = float(raw)
    except (TypeError, ValueError):
        return False, None
    if not math.isfinite(parsed):
        return False, None
    return True, parsed


def _added_row_default(column: Mapping[str, Any]) -> Any:
    """Return the initial cell value for a newly added row column.

    Args:
        column: Effective column configuration.

    Returns:
        The explicit ``default_value`` when present, else the per
        editor-type initial value (``""``, ``0``, ``False``, or the
        first select option value).

    """
    if "default_value" in column:
        default = column["default_value"]
        try:
            return copy.deepcopy(default)
        except Exception:
            return _copy_value(default)
    editor_type = column.get("editor_type", "text")
    if editor_type == "number":
        return 0
    if editor_type == "bool":
        return False
    if editor_type == "select":
        options = column.get("options") or []
        if options:
            first = options[0]
            if isinstance(first, Mapping):
                return first.get("value", "")
            return first
        return ""
    return ""


@define_component(custom_element_name="headless-data-editor")
def DataEditor(context: ComponentContext[DataEditorProps]) -> Any:
    """Render an editable data grid with inline cell editors.

    The grid binds to either a forms-module ``Field`` (``field`` prop)
    or a ``value`` (plain sequence, duck-typed scientific tabular
    object, reactive signal, reactive query result, or ``None``, plus
    optional ``on_change``); supplying both is an error. Scientific
    tabular inputs (``ArrowTableBytes``, PyArrow tables/batches,
    polars/pandas data frames, non-empty columnar mappings, and 1D/2D
    arrays) are accepted without importing optional libraries. Zero-row
    schemas retain column headers across empty rendering, dynamic row
    addition, and static resets. Optional ``max_rows`` caps materialized
    rows (``None`` means unlimited). Valid cell edits and dynamic row
    additions and deletions stage locally, write a fresh snapshot back
    to writable signals only, and report fresh copies
    (``list[dict[str, Any]]``) through ``on_change`` and ``on_diff``.
    Reactive query results stay read-only, defer data validation while
    loading or errored, and preserve local drafts across upstream
    refetches until ``reset_token`` resyncs.

    Args:
        context: Component context carrying the data editor props plus
            the ``cls``, ``cls_table``, ``cls_row``, ``cls_cell``, and
            ``cls_actions`` props.

    Returns:
        The rendered headless data editor element.

    Raises:
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.
        TypeError: When data, columns, row_key, or select options have
            an unsupported shape.
        ValueError: When ``num_rows``, an editor type, select options,
            or row keys are invalid.

    """
    props = context.props or {}
    reject_legacy_class_props(props)

    field_obj: Any = props.get("field")
    has_value = "value" in props
    value_raw: Any = props.get("value") if has_value else None
    on_change = props.get("on_change")
    on_diff = props.get("on_diff")
    if field_obj is not None and has_value:
        raise WebComPyException("DataEditor accepts either 'field' or 'value'/'on_change', not both")
    if on_change is not None and field_obj is None and not has_value:
        raise WebComPyException("DataEditor 'on_change' requires a bound 'field' or 'value'")

    num_rows_raw = props.get("num_rows", "fixed")
    if num_rows_raw is None:
        num_rows_raw = "fixed"
    if num_rows_raw not in ("fixed", "dynamic"):
        raise ValueError(f"unsupported num_rows {num_rows_raw!r}")
    is_dynamic = num_rows_raw == "dynamic"

    row_key_spec: Any = props.get("row_key")
    if row_key_spec is not None and not isinstance(row_key_spec, str) and not callable(row_key_spec):
        raise TypeError("row_key must be a string, a callable, or None")

    columns_inferred = "columns" not in props or props.get("columns") is None
    explicit_columns: list[dict[str, Any]] | None = (
        None if columns_inferred else _validate_columns(props.get("columns"))
    )
    max_rows_limit = validate_max_rows(props.get("max_rows"))
    raw_initial_schema = props.get("_initial_schema_columns")
    provided_initial_schema: list[str] | None = (
        [str(col) for col in raw_initial_schema] if raw_initial_schema is not None else None
    )

    try:
        setup_scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    except Exception:
        setup_scheduler = None

    qr_obj: Any = None
    source_signal: Any = None
    source_kind = "none"
    static_rows: list[dict[str, Any]] = []
    static_columns: list[str] | None = None
    last_qr_state_box: list[Any] = [None]
    initial_rows: list[dict[str, Any]]
    initial_columns: list[str] | None = None
    initial_keys: list[Any]
    initial_qr_deferred = False
    initial_qr_raw_is_none = False

    if field_obj is not None:
        source_kind = "field"
        source_signal = field_obj.value
        initial_tabular = normalize_tabular(source_signal.value, max_rows=max_rows_limit)
        initial_rows = initial_tabular.rows
        initial_columns = initial_tabular.columns if initial_tabular.columns is not None else provided_initial_schema
        initial_keys = _extract_row_keys(initial_rows, row_key_spec)
    elif has_value and _is_query_result(value_raw):
        source_kind = "query"
        qr_obj = value_raw
        raw_data = qr_obj.data.value
        deferred = qr_obj.error.value is not None or bool(qr_obj.is_loading.value)
        initial_qr_deferred = deferred
        initial_qr_raw_is_none = raw_data is None
        last_qr_state_box[0] = (qr_obj.data.version, deferred)
        if deferred:
            initial_rows = []
            initial_keys = []
        else:
            initial_tabular = normalize_tabular(raw_data, max_rows=max_rows_limit)
            initial_rows = initial_tabular.rows
            initial_columns = initial_tabular.columns
            initial_keys = _extract_row_keys(initial_rows, row_key_spec)
    elif has_value and isinstance(value_raw, SignalBase):
        source_kind = "signal"
        source_signal = value_raw
        initial_tabular = normalize_tabular(source_signal.value, max_rows=max_rows_limit)
        initial_rows = initial_tabular.rows
        initial_columns = initial_tabular.columns if initial_tabular.columns is not None else provided_initial_schema
        initial_keys = _extract_row_keys(initial_rows, row_key_spec)
    elif has_value:
        source_kind = "static"
        initial_tabular = normalize_tabular(value_raw, max_rows=max_rows_limit)
        initial_rows = initial_tabular.rows
        initial_columns = initial_tabular.columns
        initial_keys = _extract_row_keys(initial_rows, row_key_spec)
        static_rows = _copy_rows(initial_rows)
        static_columns = list(initial_columns) if initial_columns is not None else None
    else:
        initial_rows = []
        initial_keys = []

    target_signal: Any = None
    if (source_kind == "field" and is_bind_target(source_signal)) or (
        source_kind == "signal" and is_bind_target(source_signal)
    ):
        target_signal = source_signal

    _on_rows_sync = props.get("_on_rows_sync")

    def _emit_rows_sync(rows: Sequence[Mapping[str, Any]]) -> None:
        """Emit a fresh copy of rows to the synchronization callback.

        Args:
            rows: Rows to emit as an independent copy.

        """
        if callable(_on_rows_sync):
            _on_rows_sync(_copy_rows(rows))

    baseline_rows_box: list[list[dict[str, Any]]] = [_copy_rows(initial_rows)]
    baseline_keys_box: list[list[Any]] = [list(initial_keys)]
    staged_rows_box: list[list[dict[str, Any]]] = [_copy_rows(initial_rows)]
    staged_keys_box: list[list[Any]] = [list(initial_keys)]
    added_keys_box: list[list[Any]] = [[]]
    added_initials_box: list[dict[Any, dict[str, Any]]] = [{}]
    deleted_keys_box: list[list[Any]] = [[]]
    invalid_box: list[dict[tuple[Any, str], str]] = [{}]
    new_counter_box: list[int] = [0]
    add_event_box: list[Any] = [None]
    delete_event_box: list[Any] = [None]
    failed_empty_box: list[bool] = [False]
    last_emitted_box: list[Any] = [None]
    replace_epoch_box: list[int] = [0]
    parse_guard_box: list[bool] = [False]
    destroyed_box: list[bool] = [False]
    effective_columns_box: list[list[dict[str, Any]]] = [
        _infer_columns(initial_rows, schema_columns=initial_columns)
        if columns_inferred
        else [dict(column) for column in (explicit_columns or [])]
    ]
    editor_refs_box: list[dict[tuple[Any, str], DomNodeRef]] = [{}]
    baseline_epoch_box: list[int] = [0]
    cell_computeds_box: list[dict[str, list[Any]]] = [{}]

    rows_sig = use_state("data-editor-rows", lambda: _copy_rows(initial_rows))
    columns_sig = use_state(
        "data-editor-columns",
        lambda: [dict(column) for column in effective_columns_box[0]],
    )
    invalid_sig = use_state("data-editor-invalid", lambda: dict(invalid_box[0]))
    view_epoch_sig = use_state("data-editor-view-epoch", lambda: 0)

    def _edited_derived() -> dict[Any, dict[str, Any]]:
        """Compute changed columns per pinned baseline row key.

        Returns:
            Mapping of baseline row keys to changed-column mappings.

        """
        edited: dict[Any, dict[str, Any]] = {}
        for baseline_key, baseline_row in zip(baseline_keys_box[0], baseline_rows_box[0], strict=False):
            staged_index = _key_index(staged_keys_box[0], baseline_key)
            if staged_index < 0:
                continue
            staged_row = staged_rows_box[0][staged_index]
            changed: dict[str, Any] = {}
            for col_name, col_value in staged_row.items():
                if col_name not in baseline_row or _values_differ(baseline_row[col_name], col_value):
                    changed[col_name] = _copy_value(col_value)
            if changed:
                edited[baseline_key] = changed
        return edited

    def _staged_nonempty() -> bool:
        """Return whether any staged diff or invalid cell is pending.

        Returns:
            ``True`` when added, edited, or deleted rows exist or any
            cell is invalid.

        """
        return bool(added_keys_box[0] or deleted_keys_box[0] or invalid_box[0] or _edited_derived())

    def _is_clean() -> bool:
        """Return whether no staged diff or invalid cell is pending.

        Returns:
            ``True`` when the staged rows match the baseline cleanly.

        """
        return not _staged_nonempty()

    def _diff_payload() -> dict[str, Any]:
        """Build a fresh-copied staged diff payload.

        Returns:
            A mapping with ``added`` row copies, ``edited`` changed
            columns keyed by pinned row key, and ``deleted`` row keys.

        """
        added: list[dict[str, Any]] = []
        for added_key in added_keys_box[0]:
            staged_index = _key_index(staged_keys_box[0], added_key)
            if staged_index >= 0:
                added.append(dict(staged_rows_box[0][staged_index]))
        return {
            "added": added,
            "edited": {key: dict(changes) for key, changes in _edited_derived().items()},
            "deleted": list(deleted_keys_box[0]),
        }

    def _empty_payload() -> dict[str, Any]:
        """Build a fresh empty diff payload.

        Returns:
            An empty ``added``/``edited``/``deleted`` mapping.

        """
        return {"added": [], "edited": {}, "deleted": []}

    def _sync_signals() -> None:
        """Publish plain staged state into the reactive internal signals."""
        invalid_sig.value = dict(invalid_box[0])
        columns_sig.value = [dict(column) for column in effective_columns_box[0]]
        rows_sig.value = _copy_rows(staged_rows_box[0])
        view_epoch_sig.value = int(view_epoch_sig.value or 0) + 1

    def _guarded_clear_parse_error() -> None:
        """Clear the bound field parse error under the internal-write guard."""
        if field_obj is None:
            return
        parse_guard_box[0] = True
        try:
            with contextlib.suppress(Exception):
                field_obj._clear_parse_error()
        finally:
            parse_guard_box[0] = False

    def _guarded_set_parse_error(message: str) -> None:
        """Set the bound field parse error under the internal-write guard.

        Args:
            message: Parse error message to record on the field.

        """
        if field_obj is None:
            return
        parse_guard_box[0] = True
        try:
            with contextlib.suppress(Exception):
                field_obj._set_parse_error(message)
        finally:
            parse_guard_box[0] = False

    def _mark_field_dirty() -> None:
        """Mark the bound field dirty for a user edit."""
        if field_obj is None:
            return
        with contextlib.suppress(Exception):
            field_obj.dirty.value = True

    def _row_repeat_key(key: Any) -> str:
        """Build an epoch-scoped string key for keyed ``repeat`` reconciliation.

        Args:
            key: Pinned row key value.

        Returns:
            A unique string key scoped to the current baseline epoch and type.

        """
        return f"{baseline_epoch_box[0]}:{type(key).__qualname__}:{key!r}"

    def _destroy_cell_computeds(repeat_key: str | None = None) -> None:
        """Destroy tracked per-cell ``invalid`` computeds.

        Args:
            repeat_key: Row repeat key to clean up, or ``None`` to clean up all rows.

        """
        if repeat_key is None:
            entries = list(cell_computeds_box[0].values())
            cell_computeds_box[0].clear()
            for computeds in entries:
                for computed in computeds:
                    with contextlib.suppress(Exception):
                        consumer_destroy(computed)
            return
        computeds = cell_computeds_box[0].pop(repeat_key, None)
        if computeds:
            for computed in computeds:
                with contextlib.suppress(Exception):
                    consumer_destroy(computed)

    def _clear_to_empty() -> None:
        """Clear staged diffs, invalid cells, and rows to the empty state."""
        was_nonempty = _staged_nonempty()
        baseline_rows_box[0] = []
        baseline_keys_box[0] = []
        staged_rows_box[0] = []
        staged_keys_box[0] = []
        added_keys_box[0] = []
        added_initials_box[0] = {}
        deleted_keys_box[0] = []
        invalid_box[0] = {}
        editor_refs_box[0].clear()
        failed_empty_box[0] = True
        replace_epoch_box[0] += 1
        baseline_epoch_box[0] += 1
        _destroy_cell_computeds()
        effective_columns_box[0] = [] if columns_inferred else [dict(column) for column in (explicit_columns or [])]
        _sync_signals()
        _guarded_clear_parse_error()
        _emit_rows_sync([])
        if was_nonempty and callable(on_diff):
            on_diff(_empty_payload())

    def _apply_baseline(
        normalized_rows: list[dict[str, Any]],
        keys: list[Any],
        schema_columns: Sequence[str] | None = None,
    ) -> None:
        """Re-baseline staged rows to ``normalized_rows`` with ``keys``.

        Args:
            normalized_rows: New baseline row mappings.
            keys: Pinned row keys aligned with ``normalized_rows``.
            schema_columns: Optional ordered schema column names preserved
                from columnar sources.

        """
        was_nonempty = _staged_nonempty()
        baseline_rows_box[0] = _copy_rows(normalized_rows)
        baseline_keys_box[0] = list(keys)
        staged_rows_box[0] = _copy_rows(normalized_rows)
        staged_keys_box[0] = list(keys)
        added_keys_box[0] = []
        added_initials_box[0] = {}
        deleted_keys_box[0] = []
        invalid_box[0] = {}
        editor_refs_box[0].clear()
        failed_empty_box[0] = False
        replace_epoch_box[0] += 1
        baseline_epoch_box[0] += 1
        _destroy_cell_computeds()
        effective_columns_box[0] = (
            _infer_columns(normalized_rows, schema_columns=schema_columns)
            if columns_inferred
            else [dict(column) for column in (explicit_columns or [])]
        )
        _sync_signals()
        _guarded_clear_parse_error()
        _emit_rows_sync(staged_rows_box[0])
        if was_nonempty and callable(on_diff):
            on_diff(_empty_payload())

    def _apply_normalized(raw: Any, *, fallback_columns: Sequence[str] | None = None) -> None:
        """Normalize a raw upstream value and re-baseline to it.

        Args:
            raw: Raw upstream data value to normalize.
            fallback_columns: Optional schema columns retained when ``raw``
                is a plain row sequence with no embedded schema.

        Raises:
            TypeError: When the raw value is structurally invalid, after
                clearing staged state to empty.
            ValueError: When column lengths, array dimensionality, or row
                keys are invalid, after clearing staged state to empty.

        """
        try:
            tabular = normalize_tabular(raw, max_rows=max_rows_limit)
        except (TypeError, ValueError):
            _clear_to_empty()
            raise
        normalized = tabular.rows
        try:
            keys = _extract_row_keys(normalized, row_key_spec)
        except ValueError:
            _clear_to_empty()
            raise
        schema_columns = tabular.columns if tabular.columns is not None else fallback_columns
        _apply_baseline(normalized, keys, schema_columns=schema_columns)

    def _handle_query_current(raw_data: Any, deferred: bool) -> None:
        """Handle the current query data unless validation is deferred.

        Args:
            raw_data: Current unwrapped query data value.
            deferred: Whether an error or loading flag defers validation.

        Raises:
            TypeError: When ready query data is structurally invalid,
                after clearing staged state to empty.
            ValueError: When ready query data has invalid schema/shape or a
                clean ready load has invalid row keys, after clearing staged
                state to empty.

        """
        if deferred:
            if _is_clean():
                _emit_rows_sync([])
            return
        try:
            tabular = normalize_tabular(raw_data, max_rows=max_rows_limit)
        except (TypeError, ValueError):
            _clear_to_empty()
            raise
        normalized = tabular.rows
        if not _is_clean():
            return
        try:
            keys = _extract_row_keys(normalized, row_key_spec)
        except ValueError:
            _clear_to_empty()
            raise
        _apply_baseline(normalized, keys, schema_columns=tabular.columns)

    def _on_query_upstream(_value: Any = None) -> None:
        """Resync from the query result when its dedup state key changes.

        Args:
            _value: Ignored producer value passed by the signal runtime.

        """
        if destroyed_box[0] or qr_obj is None:
            return
        raw_data = qr_obj.data.value
        deferred = qr_obj.error.value is not None or bool(qr_obj.is_loading.value)
        state_key = (qr_obj.data.version, deferred)
        if state_key == last_qr_state_box[0]:
            return
        last_qr_state_box[0] = state_key
        _handle_query_current(raw_data, deferred)

    def _on_source_upstream(_value: Any = None) -> None:
        """Re-baseline when the bound signal or field value is replaced.

        Args:
            _value: Producer value that triggered the observer.

        """
        if destroyed_box[0]:
            return
        if last_emitted_box[0] is not None and _value is last_emitted_box[0]:
            return
        if source_signal is None:
            return
        _apply_normalized(source_signal.value)

    def _on_parse_upstream(_value: Any = None) -> None:
        """Re-baseline when an external actor clears the field parse error.

        Args:
            _value: Ignored producer value passed by the signal runtime.

        """
        if destroyed_box[0] or parse_guard_box[0] or field_obj is None:
            return
        if field_obj._parse_error.value is not None:
            return
        if not _staged_nonempty():
            return
        _apply_normalized(field_obj.value.value)

    def _on_dirty_upstream(_value: Any = None) -> None:
        """Re-baseline when an external actor clears the field dirty flag.

        Args:
            _value: Ignored producer value passed by the signal runtime.

        """
        if destroyed_box[0] or field_obj is None:
            return
        if bool(field_obj.dirty.value):
            return
        if not _staged_nonempty():
            return
        _apply_normalized(field_obj.value.value)

    def _on_reset_token(_value: Any = None) -> None:
        """Resync staged rows to the current upstream snapshot.

        Args:
            _value: Ignored producer value passed by the signal runtime.

        """
        if destroyed_box[0]:
            return
        if qr_obj is not None:
            raw_data = qr_obj.data.value
            deferred = qr_obj.error.value is not None or bool(qr_obj.is_loading.value)
            last_qr_state_box[0] = (qr_obj.data.version, deferred)
            if deferred:
                _clear_to_empty()
                return
            _apply_normalized(raw_data)
            return
        if source_kind == "static":
            _apply_normalized(_copy_rows(static_rows), fallback_columns=static_columns)
            return
        if source_signal is not None:
            current_val = source_signal.value
            fallback = provided_initial_schema if isinstance(current_val, list) and len(current_val) == 0 else None
            _apply_normalized(current_val, fallback_columns=fallback)
            return
        _apply_baseline([], [])

    def _root_state_str() -> str:
        """Return the root data state for the current upstream and rows.

        Returns:
            One of ``"error"``, ``"loading"``, ``"empty"``, or ``"ready"``.

        """
        _ = rows_sig.value
        _ = view_epoch_sig.value
        if qr_obj is not None:
            if qr_obj.error.value is not None:
                return "error"
            if bool(qr_obj.is_loading.value):
                return "loading"
            if added_keys_box[0]:
                return "ready"
            if failed_empty_box[0]:
                return "empty"
            raw_data = qr_obj.data.value
            if raw_data is None:
                return "empty"
            if _is_clean():
                return "empty" if len(rows_sig.value or []) == 0 else "ready"
            try:
                probe = normalize_tabular(raw_data, max_rows=0 if max_rows_limit == 0 else 1)
            except (TypeError, ValueError, ImportError):
                return "empty"
            return "empty" if len(probe.rows) == 0 else "ready"
        return "empty" if len(rows_sig.value or []) == 0 else "ready"

    def _rows_view() -> list[dict[str, Any]]:
        """Build reactive row view items from staged rows and columns.

        Returns:
            Row items carrying pinned keys, epoch-scoped repeat keys,
            row copies, and effective columns.

        """
        _ = view_epoch_sig.value
        rows = rows_sig.value or []
        columns = columns_sig.value or []
        items: list[dict[str, Any]] = []
        for index, row in enumerate(rows):
            key = staged_keys_box[0][index] if index < len(staged_keys_box[0]) else index
            items.append(
                {
                    "key": key,
                    "repeat_key": _row_repeat_key(key),
                    "index": index,
                    "row": dict(row),
                    "columns": [dict(column) for column in columns],
                }
            )
        return items

    def _sync_editor_properties(_value: Any = None) -> None:
        """Sync live editor control properties from staged cell values.

        Args:
            _value: Ignored producer value passed by the signal runtime.

        """
        if destroyed_box[0]:
            return
        for (key, col_name), ref in list(editor_refs_box[0].items()):
            row_index = _key_index(staged_keys_box[0], key)
            if row_index < 0:
                continue
            column = next(
                (item for item in effective_columns_box[0] if str(item.get("key") or "") == col_name),
                None,
            )
            if column is None:
                continue
            try:
                node = ref.element
            except Exception:
                continue
            staged_row = staged_rows_box[0][row_index]
            editor_type = column.get("editor_type", "text")
            with contextlib.suppress(Exception):
                if editor_type == "bool":
                    desired_checked = bool(staged_row.get(col_name))
                    if getattr(node, "checked", None) != desired_checked:
                        node.checked = desired_checked
                elif editor_type == "select":
                    current = staged_row.get(col_name)
                    desired_value = "" if current is None else str(current)
                    if getattr(node, "value", None) != desired_value:
                        node.value = desired_value
                else:
                    entry = (key, col_name)
                    desired_text = (
                        invalid_box[0][entry]
                        if entry in invalid_box[0]
                        else _display_text(staged_row.get(col_name), None)
                    )
                    if getattr(node, "value", None) != desired_text:
                        node.value = desired_text

    root_state_c = use_computed(_root_state_str)
    rows_view_c = use_computed(_rows_view)
    error_case_c = use_computed(lambda: qr_obj is not None and qr_obj.error.value is not None)

    def _loading_case() -> bool:
        """Return whether the loading case applies for the query result.

        Returns:
            ``True`` when there is no query error and loading is active.

        """
        if qr_obj is None:
            return False
        error_value = qr_obj.error.value
        loading_value = bool(qr_obj.is_loading.value)
        return error_value is None and loading_value

    loading_case_c = use_computed(_loading_case)
    empty_case_c = use_computed(lambda: root_state_c.value == "empty")
    empty_has_columns_c = use_computed(lambda: not failed_empty_box[0] and len(columns_sig.value or []) > 0)

    def _fetching_attr() -> Any:
        """Return the ``data-fetching`` attribute for the root element.

        Returns:
            ``"true"`` on ready roots while fetching, else ``False``.

        """
        if root_state_c.value != "ready" or qr_obj is None:
            return False
        return "true" if bool(qr_obj.is_fetching.value) else False

    def _stale_attr() -> Any:
        """Return the ``data-stale`` attribute for the root element.

        Returns:
            ``"true"`` on ready roots while stale, else ``False``.

        """
        if root_state_c.value != "ready" or qr_obj is None:
            return False
        return "true" if bool(qr_obj.is_stale.value) else False

    fetching_c = use_computed(_fetching_attr)
    stale_c = use_computed(_stale_attr)

    consumers: list[Any] = []
    destroyed_computeds: list[Any] = [
        root_state_c,
        rows_view_c,
        error_case_c,
        loading_case_c,
        empty_case_c,
        empty_has_columns_c,
        fetching_c,
        stale_c,
    ]

    def _destroy_consumers() -> None:
        """Detach every observer and internal computed owned by this editor."""
        destroyed_box[0] = True
        editor_refs_box[0].clear()
        added_initials_box[0].clear()
        add_event_box[0] = None
        delete_event_box[0] = None
        _destroy_cell_computeds()
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)
        consumers.clear()
        for computed in destroyed_computeds:
            with contextlib.suppress(Exception):
                consumer_destroy(computed)
        destroyed_computeds.clear()

    if qr_obj is not None and (initial_qr_deferred or initial_qr_raw_is_none):
        _emit_rows_sync([])
    else:
        _emit_rows_sync(initial_rows)

    _register_before_destroy_chained(_destroy_consumers)
    consumers.append(rows_view_c.on_after_updating(_sync_editor_properties))
    consumers.append(root_state_c.on_after_updating(_sync_editor_properties))
    consumers.append(error_case_c.on_after_updating(_sync_editor_properties))
    consumers.append(loading_case_c.on_after_updating(_sync_editor_properties))
    consumers.append(empty_case_c.on_after_updating(_sync_editor_properties))
    on_mounted(_sync_editor_properties)
    on_after_rendering(_sync_editor_properties)

    if qr_obj is not None:
        consumers.append(qr_obj.data.on_after_updating(_on_query_upstream))
        consumers.append(qr_obj.error.on_after_updating(_on_query_upstream))
        consumers.append(qr_obj.is_loading.on_after_updating(_on_query_upstream))
    elif source_signal is not None:
        consumers.append(source_signal.on_after_updating(_on_source_upstream))
    if field_obj is not None:
        consumers.append(field_obj._parse_error.on_after_updating(_on_parse_upstream))
        consumers.append(field_obj.dirty.on_after_updating(_on_dirty_upstream))
    reset_token_raw: Any = props.get("reset_token")
    if isinstance(reset_token_raw, SignalBase):
        consumers.append(reset_token_raw.on_after_updating(_on_reset_token))

    def _emit_valid_callbacks() -> None:
        """Write back writable snapshots and fire change callbacks."""
        epoch_before = replace_epoch_box[0]
        if target_signal is not None:
            copy_for_sig = _copy_rows(staged_rows_box[0])
            last_emitted_box[0] = copy_for_sig
            try:
                target_signal.value = copy_for_sig
            finally:
                last_emitted_box[0] = None
        if replace_epoch_box[0] != epoch_before:
            return
        _emit_rows_sync(staged_rows_box[0])
        if callable(on_diff):
            on_diff(_diff_payload())
        if replace_epoch_box[0] != epoch_before:
            return
        if callable(on_change):
            on_change(_copy_rows(staged_rows_box[0]))

    def _apply_valid_commit(key: Any, column: Mapping[str, Any], parsed: Any) -> None:
        """Commit a valid parsed cell value into the staged rows.

        Args:
            key: Pinned key of the edited row.
            column: Effective column configuration being edited.
            parsed: Parsed value to store in the staged row.

        """
        col_name = str(column.get("key") or "")
        row_index = _key_index(staged_keys_box[0], key)
        if row_index < 0:
            return
        staged_row = staged_rows_box[0][row_index]
        present = col_name in staged_row
        before = staged_row.get(col_name)
        entry = (key, col_name)
        was_invalid = entry in invalid_box[0]
        if present and not _values_differ(parsed, before):
            if was_invalid:
                invalid_box[0].pop(entry, None)
                if not invalid_box[0]:
                    _guarded_clear_parse_error()
                invalid_sig.value = dict(invalid_box[0])
            return
        staged_row[col_name] = parsed
        if was_invalid:
            invalid_box[0].pop(entry, None)
            if not invalid_box[0]:
                _guarded_clear_parse_error()
        invalid_sig.value = dict(invalid_box[0])
        rows_sig.value = _copy_rows(staged_rows_box[0])
        _emit_valid_callbacks()

    def _apply_invalid(key: Any, col_name: str, raw_text: str) -> None:
        """Mark a cell invalid without committing its value.

        Args:
            key: Pinned key of the edited row.
            col_name: Column being edited.
            raw_text: Uncommitted typed text retained for display.

        """
        entry = (key, col_name)
        if invalid_box[0].get(entry) != raw_text or entry not in invalid_box[0]:
            invalid_box[0][entry] = raw_text
            invalid_sig.value = dict(invalid_box[0])
        _guarded_set_parse_error("Invalid number")

    def _number_reference(key: Any, col_name: str, staged_row: Mapping[str, Any]) -> Any:
        """Return the reference value used to parse a number cell edit.

        Args:
            key: Pinned key of the edited row.
            col_name: Column being edited.
            staged_row: Current staged row carrying the cell value.

        Returns:
            The non-``None`` baseline value for baseline rows, the
            staged initial value for added rows, or ``None``.

        """
        baseline_index = _key_index(baseline_keys_box[0], key)
        if baseline_index >= 0:
            baseline_value = baseline_rows_box[0][baseline_index].get(col_name)
            return baseline_value
        initial_row = added_initials_box[0].get(key)
        if initial_row is not None:
            return initial_row.get(col_name)
        return staged_row.get(col_name)

    def _commit_textual(ev: Any, key: Any, column: Mapping[str, Any]) -> None:
        """Commit a text or number cell edit from an input event.

        Args:
            ev: Input or change event carrying the typed value.
            key: Pinned key of the edited row.
            column: Effective column configuration being edited.

        """
        if not bool(column.get("editable", True)):
            return
        row_index = _key_index(staged_keys_box[0], key)
        if row_index < 0:
            return
        _mark_field_dirty()
        col_name = str(column.get("key") or "")
        raw = _event_raw(ev)
        if column.get("editor_type", "text") == "number":
            if isinstance(raw, str) and raw == "":
                if "default_value" in column and column["default_value"] is None:
                    _apply_valid_commit(key, column, None)
                else:
                    _apply_invalid(key, col_name, "")
                return
            reference = _number_reference(key, col_name, staged_rows_box[0][row_index])
            valid, parsed = _parse_number(raw, reference, column)
            if not valid:
                raw_text = raw if isinstance(raw, str) else "" if raw is None else str(raw)
                _apply_invalid(key, col_name, raw_text)
                return
            _apply_valid_commit(key, column, parsed)
            return
        parsed_text = "" if raw is None else raw if isinstance(raw, str) else str(raw)
        _apply_valid_commit(key, column, parsed_text)

    def _commit_bool(ev: Any, key: Any, column: Mapping[str, Any]) -> None:
        """Commit a boolean cell edit from a checkbox change event.

        Args:
            ev: Change event carrying the checkbox state.
            key: Pinned key of the edited row.
            column: Effective column configuration being edited.

        """
        if not bool(column.get("editable", True)):
            return
        row_index = _key_index(staged_keys_box[0], key)
        if row_index < 0:
            return
        _mark_field_dirty()
        current = staged_rows_box[0][row_index].get(str(column.get("key") or ""))
        parsed = _event_checked(ev, bool(current) if isinstance(current, bool) else False)
        _apply_valid_commit(key, column, parsed)

    def _commit_select(ev: Any, key: Any, column: Mapping[str, Any]) -> None:
        """Commit a select cell edit from a select change event.

        Args:
            ev: Change event carrying the selected value.
            key: Pinned key of the edited row.
            column: Effective column configuration being edited.

        """
        if not bool(column.get("editable", True)):
            return
        if _key_index(staged_keys_box[0], key) < 0:
            return
        _mark_field_dirty()
        raw = _event_raw(ev)
        parsed = "" if raw is None else raw if isinstance(raw, str) else str(raw)
        _apply_valid_commit(key, column, parsed)

    def _allocate_new_key() -> str:
        """Allocate the next monotonic disjoint added-row key.

        Returns:
            The next ``"new-N"`` key unused by staged or baseline rows.

        """
        while True:
            candidate = f"new-{new_counter_box[0]}"
            new_counter_box[0] += 1
            if _key_index(staged_keys_box[0], candidate) < 0 and _key_index(baseline_keys_box[0], candidate) < 0:
                return candidate

    def _add_row(_ev: Any = None) -> None:
        """Append a new staged row initialized from effective columns.

        Args:
            _ev: Ignored click event passed by the signal runtime.

        """
        if _ev is not None:
            if _ev is add_event_box[0]:
                return
            add_event_box[0] = _ev
        if _root_state_str() in ("loading", "error"):
            return
        new_row: dict[str, Any] = {}
        for column in effective_columns_box[0]:
            new_row[str(column.get("key") or "")] = _added_row_default(column)
        key = _allocate_new_key()
        _mark_field_dirty()
        staged_keys_box[0].append(key)
        staged_rows_box[0].append(new_row)
        added_keys_box[0].append(key)
        added_initials_box[0][key] = dict(new_row)
        rows_sig.value = _copy_rows(staged_rows_box[0])
        _emit_valid_callbacks()

    def _delete_row(key: Any, _ev: Any = None) -> None:
        """Remove a staged row and clear its invalid cell entries.

        Args:
            key: Pinned key of the row to delete.
            _ev: Ignored click event passed by the signal runtime.

        """
        if _ev is not None:
            last_delete = delete_event_box[0]
            if isinstance(last_delete, tuple) and last_delete[0] is _ev and _keys_equal(last_delete[1], key):
                return
            delete_event_box[0] = (_ev, key)
        row_index = _key_index(staged_keys_box[0], key)
        if row_index < 0:
            return
        _mark_field_dirty()
        staged_keys_box[0].pop(row_index)
        staged_rows_box[0].pop(row_index)
        added_index = _key_index(added_keys_box[0], key)
        if added_index >= 0:
            added_keys_box[0].pop(added_index)
            added_initials_box[0].pop(key, None)
        else:
            deleted_keys_box[0].append(key)
        stale_refs = [ref_key for ref_key in editor_refs_box[0] if _keys_equal(ref_key[0], key)]
        for ref_key in stale_refs:
            editor_refs_box[0].pop(ref_key, None)
        _destroy_cell_computeds(_row_repeat_key(key))
        stale_entries = [entry for entry in invalid_box[0] if _keys_equal(entry[0], key)]
        for entry in stale_entries:
            invalid_box[0].pop(entry, None)
        if stale_entries and not invalid_box[0]:
            _guarded_clear_parse_error()
        invalid_sig.value = dict(invalid_box[0])
        rows_sig.value = _copy_rows(staged_rows_box[0])
        _emit_valid_callbacks()

    def _on_retry(_ev: Any = None) -> None:
        """Schedule a query refetch on the async scheduler port.

        Args:
            _ev: Ignored click event passed by the signal runtime.

        """
        if qr_obj is None:
            return

        async def _run_refetch() -> None:
            """Await the query refetch, reporting failures as unhandled."""
            try:
                result = qr_obj.refetch()
                if inspect.isawaitable(result):
                    await result
            except Exception as err:
                from webcompy.elements.types._error_boundary import report_unhandled_error

                report_unhandled_error(err)

        coro = _run_refetch()
        scheduler = setup_scheduler
        if scheduler is None:
            try:
                scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
            except Exception:
                scheduler = None
        if scheduler is not None:
            try:
                scheduler.schedule(coro, render=False)
            except Exception:
                with contextlib.suppress(Exception):
                    coro.close()
            return
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            warnings.warn(
                "webcompy.ui: no AsyncSchedulerPort or running event loop; dropping scheduled coroutine",
                RuntimeWarning,
                stacklevel=2,
            )
            with contextlib.suppress(Exception):
                coro.close()
            return
        _aio_run_task(coro)

    def _make_add_button() -> Any:
        """Build the dynamic Add-row button.

        Returns:
            A button element that appends a staged row on click.

        """
        return create_element(
            "button",
            {
                "type": "button",
                "class": cls_attr(_ADD_CLASS, None),
                "aria-label": "Add row",
                event("click"): lambda _ev: _add_row(_ev),
            },
            "Add row",
        )

    def _make_actions() -> Any:
        """Build the actions container holding the Add-row button.

        Returns:
            A ``div`` wrapping the Add-row button.

        """
        return create_element(
            "div",
            {"class": cls_attr(_ACTIONS_CLASS, props.get("cls_actions", None))},
            _make_add_button(),
        )

    def _make_editor(key: Any, column: dict[str, Any], row: dict[str, Any], invalid_raw: Any) -> Any:
        """Build the inline editor control for one editable cell.

        Args:
            key: Pinned key of the cell row.
            column: Effective column configuration for the cell.
            row: Staged row snapshot carrying the current value.
            invalid_raw: Retained invalid draft text, or ``None``.

        Returns:
            The native editor element for the column editor type.

        """
        col_name = str(column.get("key") or "")
        editor_type = column.get("editor_type", "text")
        editor_ref = DomNodeRef()
        editor_refs_box[0][(key, col_name)] = editor_ref
        if editor_type == "bool":
            return create_element(
                "input",
                {
                    noderef: editor_ref,
                    "type": "checkbox",
                    "checked": bool(row.get(col_name)),
                    "class": cls_attr(_INPUT_CLASS, None),
                    event("change"): lambda ev, k=key, c=dict(column): _commit_bool(ev, k, c),
                },
            )
        if editor_type == "select":
            current = row.get(col_name)
            current_text = "" if current is None else str(current)
            options: list[Any] = []
            for option in column.get("options") or []:
                if isinstance(option, Mapping):
                    option_value = option.get("value", "")
                    option_label = option.get("label") or option_value
                else:
                    option_value = option
                    option_label = option
                options.append(
                    create_element(
                        "option",
                        {"value": str(option_value), "selected": str(option_value) == current_text},
                        str(option_label),
                    )
                )
            return create_element(
                "select",
                {
                    noderef: editor_ref,
                    "value": current_text,
                    "class": cls_attr(_INPUT_CLASS, None),
                    event("change"): lambda ev, k=key, c=dict(column): _commit_select(ev, k, c),
                },
                *options,
            )
        text_value = invalid_raw if invalid_raw is not None else _display_text(row.get(col_name), None)
        handler = lambda ev, k=key, c=dict(column): _commit_textual(ev, k, c)
        return create_element(
            "input",
            {
                noderef: editor_ref,
                "type": "number" if editor_type == "number" else "text",
                "value": text_value,
                "class": cls_attr(_INPUT_CLASS, None),
                event("input"): handler,
                event("change"): handler,
            },
        )

    def _make_header(column: dict[str, Any]) -> Any:
        """Build one header cell for an effective column.

        Args:
            column: Effective column configuration.

        Returns:
            A ``th`` element labeled by the column label or key.

        """
        label = column.get("label") or column.get("key") or ""
        return create_element(
            "th",
            {"scope": "col", "class": cls_attr(_HEADER_CLASS, None)},
            str(label),
        )

    def _make_row(item: dict[str, Any], repeat_key: str) -> Any:
        """Build one body row for a staged row view item.

        Args:
            item: Row view item with pinned key, row, and columns.
            repeat_key: Epoch-scoped key assigned to the repeated row.

        Returns:
            A ``tr`` element with one cell per effective column.

        """
        _destroy_cell_computeds(repeat_key)
        key = item["key"]
        row: dict[str, Any] = item["row"]
        columns: list[dict[str, Any]] = item["columns"]
        cells: list[Any] = []
        for column in columns:
            col_name = str(column.get("key") or "")

            def _cell_state(rk: Any = key, cn: str = col_name) -> Any:
                invalid = invalid_sig.value or {}
                return (
                    "invalid"
                    if any(entry_col == cn and _keys_equal(entry_key, rk) for entry_key, entry_col in invalid)
                    else False
                )

            cell_state_c = use_computed(_cell_state)
            cell_computeds_box[0].setdefault(repeat_key, []).append(cell_state_c)
            td_attrs: dict[str, Any] = {
                "class": cls_attr(_CELL_CLASS, props.get("cls_cell", None)),
                "data-state": cell_state_c,
            }
            if bool(column.get("editable", True)):
                cells.append(
                    create_element(
                        "td",
                        td_attrs,
                        _make_editor(key, column, row, invalid_box[0].get((key, col_name))),
                    )
                )
            else:
                cells.append(
                    create_element(
                        "td",
                        td_attrs,
                        _display_text(row.get(col_name), column.get("formatter")),
                    )
                )
        if is_dynamic:
            cells.append(
                create_element(
                    "td",
                    {"class": cls_attr(_ACTIONS_CLASS, props.get("cls_actions", None))},
                    create_element(
                        "button",
                        {
                            "type": "button",
                            "class": cls_attr(_DELETE_CLASS, None),
                            "aria-label": "Delete row",
                            event("click"): lambda _ev, k=key: _delete_row(k, _ev),
                        },
                        "Delete",
                    ),
                )
            )
        return create_element(
            "tr",
            {"class": cls_attr(_ROW_CLASS, props.get("cls_row", None))},
            *cells,
        )

    def _make_table() -> Any:
        """Build the data table with header and body repeats.

        Returns:
            The ``table`` element for the ready state.

        """
        thead = create_element(
            "thead",
            {},
            create_element("tr", {}, repeat(columns_sig, _make_header)),
        )
        tbody = create_element("tbody", {}, repeat(rows_view_c, _make_row, key=lambda item: item["repeat_key"]))
        children: list[Any] = [
            create_element(
                "table",
                {"class": cls_attr(_TABLE_CLASS, props.get("cls_table", None))},
                thead,
                tbody,
            )
        ]
        if is_dynamic:
            children.append(_make_actions())
        return create_element("div", {}, *children)

    def _make_loading() -> Any:
        """Build the loading status view.

        Returns:
            A status element announcing the loading state.

        """
        _destroy_cell_computeds()
        return create_element(
            "div",
            {"class": cls_attr(_LOADING_CLASS, None), "role": "status"},
            "Loading…",
        )

    def _make_error() -> Any:
        """Build the error view with its Retry action.

        Returns:
            An alert element with the error detail and Retry button.

        """
        _destroy_cell_computeds()
        error_value = qr_obj.error.value if qr_obj is not None else None
        detail = str(error_value) if error_value is not None else "An error occurred"
        return create_element(
            "div",
            {"class": cls_attr(_ERROR_CLASS, None), "role": "alert"},
            create_element("span", {}, f"Error: {detail}"),
            create_element(
                "button",
                {
                    "type": "button",
                    "class": cls_attr(_RETRY_CLASS, None),
                    event("click"): lambda _ev: _on_retry(_ev),
                },
                "Retry",
            ),
        )

    def _make_empty_header_table() -> Any:
        """Build a header-only table preserving zero-row column schemas.

        Returns:
            A header-only ``table`` element.

        """
        return create_element(
            "table",
            {"class": cls_attr(_TABLE_CLASS, props.get("cls_table", None))},
            create_element(
                "thead",
                {},
                create_element("tr", {}, repeat(columns_sig, _make_header)),
            ),
        )

    def _make_empty() -> Any:
        """Build the empty state view.

        Returns:
            An empty-state element, retaining headers for valid zero-row
            schemas and the Add-row button when dynamic.

        """
        _destroy_cell_computeds()
        children: list[Any] = [
            switch({"case": empty_has_columns_c, "generator": _make_empty_header_table}),
            create_element(
                "div",
                {"class": cls_attr(_EMPTY_CLASS, None)},
                "No data available",
            ),
        ]
        if is_dynamic:
            children.append(_make_actions())
        return create_element("div", {}, *children)

    root_attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "data-state": root_state_c,
        "data-fetching": fetching_c,
        "data-stale": stale_c,
    }
    return create_element(
        "div",
        root_attrs,
        switch(
            {"case": error_case_c, "generator": _make_error},
            {"case": loading_case_c, "generator": _make_loading},
            {"case": empty_case_c, "generator": _make_empty},
            default=_make_table,
        ),
    )
