"""Themed DataEditor component for inline editing of tabular rows."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any, Literal, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._data_editor import DataEditor as HeadlessDataEditor
from webcompy.ui.headless._data_editor import EditorColumnConfig
from webcompy.ui.headless._data_table import ColumnConfig

if TYPE_CHECKING:
    from webcompy.elements.types import ElementAbstract

__all__ = ["DataEditor", "DataEditorProps", "EditorColumnConfig", "ThemedDataEditorProps"]


class ThemedDataEditorProps(TypedDict, total=False):
    """Props accepted by the themed ``DataEditor`` component."""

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


DataEditorProps = ThemedDataEditorProps

_FRAMEWORK_CLASS = "webcompy-data-editor"
_TABLE_CLASS = "webcompy-data-editor-table"
_ROW_CLASS = "webcompy-data-editor-row"
_CELL_CLASS = "webcompy-data-editor-cell"
_ACTIONS_CLASS = "webcompy-data-editor-actions"

_FORWARDED_PROPS = ("field", "columns", "max_rows", "on_change", "on_diff", "row_key", "num_rows", "reset_token")


@define_component(custom_element_name="webcompy-data-editor")
def DataEditor(context: ComponentContext[ThemedDataEditorProps]) -> Any:
    """Render a themed editable data grid composing the headless editor.

    Composes the headless ``DataEditor`` with the default
    ``webcompy-data-editor`` classes. Inline editing, query states,
    column inference, dynamic rows, and diff reporting follow the
    headless component contract; user classes are appended after the
    themed defaults. Legacy ``class_name``/``class_*`` props raise
    ``TypeError``.

    Args:
        context: Component context carrying the data editor props plus
            the ``cls``, ``cls_table``, ``cls_row``, ``cls_cell``, and
            ``cls_actions`` props.

    Returns:
        The rendered themed data editor element.

    Raises:
        WebComPyException: When both binding modes are supplied or
            ``on_change`` is given without a bound value.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    if props.get("field") is not None and "value" in props:
        raise WebComPyException("DataEditor accepts either 'field' or 'value'/'on_change', not both")
    if props.get("on_change") is not None and props.get("field") is None and "value" not in props:
        raise WebComPyException("DataEditor 'on_change' requires a bound 'field' or 'value'")
    headless_props: dict[str, Any] = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "cls_table": cls_attr(_TABLE_CLASS, props.get("cls_table", None)),
        "cls_row": cls_attr(_ROW_CLASS, props.get("cls_row", None)),
        "cls_cell": cls_attr(_CELL_CLASS, props.get("cls_cell", None)),
        "cls_actions": cls_attr(_ACTIONS_CLASS, props.get("cls_actions", None)),
    }
    if "value" in props:
        headless_props["value"] = props["value"]
    for prop_name in _FORWARDED_PROPS:
        if prop_name in props:
            headless_props[prop_name] = props[prop_name]
    if "_on_rows_sync" in props:
        headless_props["_on_rows_sync"] = props["_on_rows_sync"]
    if "_initial_schema_columns" in props:
        headless_props["_initial_schema_columns"] = props["_initial_schema_columns"]
    return HeadlessDataEditor(cast("Any", headless_props))


def _create_data_editor_with_sync(
    props: ThemedDataEditorProps,
    *,
    on_rows_sync: Callable[[list[dict[str, Any]]], None],
) -> ElementAbstract:
    """Create a themed data editor forwarding a rows synchronization callback.

    Args:
        props: Themed data editor props forwarded to the editor.
        on_rows_sync: Callback receiving fresh copies of the current rows whenever the editor synchronizes its staged rows.

    Returns:
        The rendered themed data editor element.

    """
    return cast("ElementAbstract", DataEditor(**props, _on_rows_sync=on_rows_sync))
