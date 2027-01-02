"""Themed DataTable component rendering tabular data."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, Literal, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._data_table import ColumnConfig
from webcompy.ui.headless._data_table import DataTable as HeadlessDataTable
from webcompy.ui.headless._data_table import DataTableProps as HeadlessDataTableProps

__all__ = ["ColumnConfig", "DataTable", "DataTableProps", "ThemedDataTableProps"]


class ThemedDataTableProps(TypedDict, total=False):
    """Props accepted by the themed ``DataTable`` component."""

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


DataTableProps = ThemedDataTableProps

_FRAMEWORK_CLASS = "webcompy-data-table"
_TOOLBAR_CLASS = "webcompy-data-table-toolbar"
_TABLE_CLASS = "webcompy-data-table-table"
_THEAD_CLASS = "webcompy-data-table-thead"
_TBODY_CLASS = "webcompy-data-table-tbody"
_ROW_CLASS = "webcompy-data-table-row"
_CELL_CLASS = "webcompy-data-table-cell"
_HEADER_CLASS = "webcompy-data-table-header"
_HEADER_BUTTON_CLASS = "webcompy-data-table-header-button"
_FOOTER_CLASS = "webcompy-data-table-footer"
_EMPTY_CLASS = "webcompy-data-table-empty"
_LOADING_CLASS = "webcompy-data-table-loading"
_ERROR_CLASS = "webcompy-data-table-error"
_FILTER_CLASS = "webcompy-data-table-filter"
_EXPORT_CLASS = "webcompy-data-table-export"
_STATUS_CLASS = "webcompy-data-table-status"
_RETRY_CLASS = "webcompy-data-table-retry"

_PAGINATION_CLASS = "webcompy-pagination"
_PAGINATION_LIST_CLASS = "webcompy-pagination-list"
_PAGINATION_ITEM_CLASS = "webcompy-pagination-item"
_PAGINATION_BUTTON_CLASS = "webcompy-pagination-button"
_PAGINATION_PREV_CLASS = "webcompy-pagination-prev"
_PAGINATION_NEXT_CLASS = "webcompy-pagination-next"
_PAGINATION_ELLIPSIS_CLASS = "webcompy-pagination-ellipsis"

_FORWARDED_PROPS = (
    "data",
    "columns",
    "row_key",
    "max_rows",
    "filter_query",
    "filterable",
    "sortable",
    "page_size",
    "page",
    "manual",
    "manual_pagination",
    "manual_sorting",
    "manual_filtering",
    "total_rows",
    "on_page_change",
    "sort_by",
    "sort_direction",
    "on_sort_change",
    "on_filter_change",
    "filter_debounce_ms",
    "on_export",
    "loading",
    "fetching",
    "selectable",
    "selected_keys",
    "on_selection_change",
    "exportable",
    "export_filename",
    "empty_message",
    "loading_message",
)


@define_component(custom_element_name="webcompy-data-table")
def DataTable(context: ComponentContext[ThemedDataTableProps]) -> Any:
    """Render a themed data table with filtering, sorting, and pagination.

    Composes the headless ``DataTable`` with the default
    ``webcompy-data-table`` classes whose token-based rules live in the
    shipped primitives stylesheet, including themed styling for the
    footer pagination. Row normalization, query states, the
    filter-sort-paginate pipeline, controlled/manual modes, selection,
    and CSV or custom export follow the headless component contract;
    user classes are appended after the themed defaults. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the data table props plus
            the ``cls`` and ``cls_*`` part props.

    Returns:
        The rendered themed data table element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    headless_props: HeadlessDataTableProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_toolbar": cls_attr(_TOOLBAR_CLASS, props.get("cls_toolbar", None)),
        "cls_table": cls_attr(_TABLE_CLASS, props.get("cls_table", None)),
        "cls_thead": cls_attr(_THEAD_CLASS, props.get("cls_thead", None)),
        "cls_tbody": cls_attr(_TBODY_CLASS, props.get("cls_tbody", None)),
        "cls_row": cls_attr(_ROW_CLASS, props.get("cls_row", None)),
        "cls_cell": cls_attr(_CELL_CLASS, props.get("cls_cell", None)),
        "cls_header": cls_attr(_HEADER_CLASS, props.get("cls_header", None)),
        "cls_footer": cls_attr(_FOOTER_CLASS, props.get("cls_footer", None)),
        "cls_empty": cls_attr(_EMPTY_CLASS, props.get("cls_empty", None)),
        "cls_loading": cls_attr(_LOADING_CLASS, props.get("cls_loading", None)),
        "cls_error": cls_attr(_ERROR_CLASS, props.get("cls_error", None)),
    }
    any_props: dict[str, Any] = cast("dict[str, Any]", headless_props)
    any_props["filter_cls"] = _FILTER_CLASS
    any_props["export_cls"] = _EXPORT_CLASS
    any_props["status_cls"] = _STATUS_CLASS
    any_props["header_button_cls"] = _HEADER_BUTTON_CLASS
    any_props["retry_cls"] = _RETRY_CLASS
    any_props["pagination_cls"] = cls_attr(_PAGINATION_CLASS, None)
    any_props["pagination_cls_list"] = cls_attr(_PAGINATION_LIST_CLASS, None)
    any_props["pagination_cls_item"] = cls_attr(_PAGINATION_ITEM_CLASS, None)
    any_props["pagination_cls_button"] = cls_attr(_PAGINATION_BUTTON_CLASS, None)
    any_props["pagination_cls_prev"] = cls_attr(_PAGINATION_PREV_CLASS, None)
    any_props["pagination_cls_next"] = cls_attr(_PAGINATION_NEXT_CLASS, None)
    any_props["pagination_cls_ellipsis"] = cls_attr(_PAGINATION_ELLIPSIS_CLASS, None)
    for prop_name in _FORWARDED_PROPS:
        if props.get(prop_name) is not None:
            any_props[prop_name] = props[prop_name]  # type: ignore[literal-required]
    return HeadlessDataTable(headless_props)  # type: ignore[call-arg]
