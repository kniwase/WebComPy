"""Data display and editor components documentation page."""

import json
from typing import Any, ClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import button, div, h3, p, slot
from webcompy.reactive_view import reactive_view
from webcompy.router import RouterContext
from webcompy.signal import Signal, use_state
from webcompy.template import load_markdown_document
from webcompy.ui import (
    ColumnConfig,
    DataEditor,
    DataTable,
    EditorColumnConfig,
    EmptyState,
    JsonViewer,
    KeyValue,
    Stat,
    StatusBox,
)

from ...components.docs_page import docs_page_template


class DataDemoStyles(StyleSheet):
    root: ClassVar[Any] = {
        ".ui-data-demo": {"display": "grid", "gap": "var(--space-3)", "margin": "var(--space-4) 0"},
        ".ui-data-demo-panel": {
            "display": "grid",
            "gap": "var(--space-2)",
            "padding": "var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-card)",
        },
        ".ui-data-demo-row": {
            "display": "flex",
            "flex-wrap": "wrap",
            "gap": "var(--space-2)",
            "align-items": "center",
        },
        ".ui-data-demo-stats": {
            "display": "grid",
            "grid-template-columns": "repeat(auto-fit, minmax(12rem, 1fr))",
            "gap": "var(--space-3)",
        },
        ".ui-data-demo-readout": {
            "font-size": "var(--font-size-sm)",
            "color": "var(--color-fg-muted)",
            "margin": "0",
        },
    }


@define_component(cls=DataDemoStyles.root)
def DataDemo(context: ComponentContext[None]):
    table_rows: list[dict[str, Any]] = [
        {"id": "u01", "name": "Ada Lovelace", "role": "Admin", "score": 98},
        {"id": "u02", "name": "Grace Hopper", "role": "Editor", "score": 91},
        {"id": "u03", "name": "Alan Turing", "role": "Viewer", "score": 87},
        {"id": "u04", "name": "Radia Perlman", "role": "Editor", "score": 76},
        {"id": "u05", "name": "Barbara Liskov", "role": "Admin", "score": 94},
        {"id": "u06", "name": "Donald Knuth", "role": "Viewer", "score": 68},
        {"id": "u07", "name": "Margaret Hamilton", "role": "Editor", "score": 89},
        {"id": "u08", "name": "Tim Berners-Lee", "role": "Viewer", "score": 72},
        {"id": "u09", "name": "Linus Torvalds", "role": "Admin", "score": 83},
        {"id": "u10", "name": "Guido van Rossum", "role": "Editor", "score": 79},
    ]
    table_columns: list[ColumnConfig] = [
        ColumnConfig(key="id", label="ID"),
        ColumnConfig(key="name", label="Name"),
        ColumnConfig(key="role", label="Role"),
        ColumnConfig(key="score", label="Score", align="right"),
    ]
    table_selected_keys: Signal[list[Any]] = use_state(lambda: [])
    selected_count = use_state(lambda: 0)

    def _on_selection_change(keys: Any) -> None:
        selected_count.value = len(list(keys))

    editor_rows: Signal[list[dict[str, Any]]] = use_state(
        lambda: [
            {"id": "r1", "name": "Ada", "score": 42, "active": True, "color": "red"},
            {"id": "r2", "name": "Grace", "score": 37, "active": False, "color": "blue"},
            {"id": "r3", "name": "Alan", "score": 25, "active": True, "color": "green"},
        ]
    )
    editor_columns: list[EditorColumnConfig] = [
        {"key": "id", "label": "ID", "editor_type": "text", "editable": False, "default_value": ""},
        {"key": "name", "label": "Name", "editor_type": "text", "default_value": ""},
        {"key": "score", "label": "Score", "editor_type": "number", "align": "right", "default_value": 0},
        {"key": "active", "label": "Active", "editor_type": "bool", "default_value": False},
        {
            "key": "color",
            "label": "Color",
            "editor_type": "select",
            "options": [
                {"value": "red", "label": "Red"},
                {"value": "blue", "label": "Blue"},
                {"value": "green", "label": "Green"},
            ],
            "default_value": "red",
        },
    ]
    editor_count = use_state(lambda: 3)
    diff_text = use_state(lambda: "No edits yet — edit a cell, add, or delete a row.")

    def _on_editor_change(rows: list[dict[str, Any]]) -> None:
        if editor_rows.value != rows:
            editor_rows.value = [dict(row) for row in rows]
        editor_count.value = len(rows)

    def _on_editor_diff(diff: dict[str, Any]) -> None:
        diff_text.value = json.dumps(diff, default=str, sort_keys=True)

    status_state = use_state(lambda: "running")
    status_expanded = use_state(lambda: True)

    def _on_status_toggle(is_open: bool) -> None:
        status_expanded.value = is_open

    def _make_status_setter(value: str):
        def _handler(_e: Any) -> None:
            status_state.value = value

        return _handler

    has_rows = use_state(lambda: True)
    sample_rows: list[str] = [
        "Ada Lovelace — Admin",
        "Grace Hopper — Editor",
        "Alan Turing — Viewer",
    ]

    def _restore_rows(_e: Any) -> None:
        has_rows.value = True

    def _toggle_rows(_e: Any) -> None:
        has_rows.value = not has_rows.value

    with reactive_view() as table_view:
        table_view.set(p(cls="ui-data-demo-readout")[f"Selected rows: {selected_count.value}"])

    with reactive_view() as editor_view:
        editor_view.set(
            p(cls="ui-data-demo-readout")[f"Editor rows: {editor_count.value} · Latest diff: {diff_text.value}"]
        )

    with reactive_view() as status_view:
        status_view.set(
            p(cls="ui-data-demo-readout")[
                f"Status: {status_state.value} · Expanded: {'yes' if status_expanded.value else 'no'}"
            ]
        )

    with reactive_view() as toggle_label_view:
        if has_rows.value:
            toggle_label_view.set("Clear sample rows")
        else:
            toggle_label_view.set("Show sample rows")

    with reactive_view() as empty_view:
        if has_rows.value:
            empty_view.set(div(cls="ui-data-demo-panel")[[p(key=row)[row] for row in sample_rows]])
        else:
            empty_view.set(
                EmptyState(
                    title="No records yet",
                    description="There are no rows to display. Restore the sample data to continue.",
                )[
                    slot(
                        "action",
                        lambda: button(on_click=_restore_rows)["Restore sample data"],
                    )
                ]
            )

    return div(cls="ui-data-demo")[
        h3["DataTable"],
        DataTable(
            data=table_rows,
            columns=table_columns,
            row_key="id",
            filterable=True,
            sortable=True,
            selectable=True,
            selected_keys=table_selected_keys,
            on_selection_change=_on_selection_change,
            page_size=4,
        ),
        table_view,
        h3["DataEditor"],
        DataEditor(
            value=editor_rows,
            columns=editor_columns,
            num_rows="dynamic",
            row_key="id",
            on_change=_on_editor_change,
            on_diff=_on_editor_diff,
        ),
        editor_view,
        h3["Stat"],
        div(cls="ui-data-demo-stats")[
            Stat(
                label="Active users",
                value="12,480",
                delta=12.5,
                delta_label="vs last month",
                sparkline=[3, 5, 4, 8, 7, 11],
            ),
            Stat(
                label="Churn rate",
                value="1.8%",
                delta=-0.4,
                delta_label="vs last month",
                inverse=True,
                sparkline=[5, 4, 4, 3, 3, 2],
            ),
            Stat(
                label="Server errors",
                value=7,
                delta=0,
                delta_label="this week",
                sparkline=[1, 2, 1, 1, 2, 1],
            ),
        ],
        h3["KeyValue"],
        KeyValue(
            items=[
                ("Environment", "production"),
                ("Region", "ap-northeast-1"),
                ("Version", "1.4.2"),
            ],
            copyable=True,
            layout="horizontal",
        ),
        KeyValue(
            items={"Owner": "platform-team", "Escalation": "on-call"},
            copyable=True,
            layout="vertical",
        ),
        h3["JsonViewer"],
        JsonViewer(
            data={
                "user": {
                    "name": "Ada",
                    "city": "Tokyo",
                    "roles": ["admin", "editor"],
                    "profile": {"city": "Tokyo", "skills": ["python", "typescript"]},
                },
                "orders": [
                    {"id": 1001, "total": 59.5},
                    {"id": 1002, "total": 12.0},
                ],
                "flags": {"beta": True},
            },
            expand_depth=2,
            copyable=True,
            root_name="payload",
        ),
        h3["StatusBox"],
        div(cls="ui-data-demo-row")[
            button(on_click=_make_status_setter("running"))["Running"],
            button(on_click=_make_status_setter("complete"))["Complete"],
            button(on_click=_make_status_setter("error"))["Error"],
        ],
        StatusBox(
            label="Import job",
            state=status_state,
            expanded=status_expanded,
            steps=[
                "Queued",
                "Fetching source data",
                "Transforming rows",
                "Rendering results",
            ],
            on_toggle=_on_status_toggle,
        )[
            slot(
                lambda: p[
                    "The import reads the source file, validates each row, and renders the result. "
                    "Click the header to collapse or expand this box."
                ]
            )
        ],
        status_view,
        h3["EmptyState"],
        button(on_click=_toggle_rows)[toggle_label_view],
        empty_view,
    ]


@define_component()
async def UiDataPage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/ui_data.md",
        copyable_code_blocks=True,
        heading_anchors=True,
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template(
        doc,
        context.props.path,
        extra_content=DataDemo(),
        before_heading_id="notes--caveats",
    )
