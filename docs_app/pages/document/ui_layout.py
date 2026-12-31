"""Layout components documentation page."""

from typing import Any, ClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import button, div, h3, p, slot, span
from webcompy.reactive_view import reactive_view
from webcompy.router import RouterContext
from webcompy.signal import use_computed, use_state
from webcompy.template import load_markdown_document
from webcompy.ui import AppShell, Card, Container, Grid, Sidebar, SplitPane, Stack

from ...components.docs_page import docs_page_template


class LayoutDemoStyles(StyleSheet):
    root: ClassVar[Any] = {
        ".ui-layout-demo": {"display": "grid", "gap": "var(--space-4)", "margin": "var(--space-4) 0"},
        ".ui-layout-section": {"display": "grid", "gap": "var(--space-2)"},
        ".ui-layout-row": {
            "display": "flex",
            "flex-wrap": "wrap",
            "gap": "var(--space-2)",
            "align-items": "center",
        },
        ".ui-layout-readout": {"font-size": "var(--font-size-sm)", "color": "var(--color-fg-muted)"},
        ".ui-layout-switcher-active": {
            "font-weight": "600",
            "border-color": "var(--color-accent)",
            "background-color": "var(--color-bg-elevated)",
            "color": "var(--color-fg)",
        },
        ".ui-layout-cell": {
            "display": "flex",
            "align-items": "center",
            "min-height": "2.5rem",
            "padding": "var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-subtle)",
            "color": "var(--color-fg)",
        },
        ".ui-layout-sample-box": {
            "padding": "var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-subtle)",
            "color": "var(--color-fg)",
        },
        ".ui-layout-split-frame": {
            "height": "10rem",
            "padding": "var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-card)",
        },
        ".ui-layout-pane": {
            "display": "flex",
            "align-items": "flex-start",
            "height": "100%",
            "min-height": "6rem",
            "padding": "var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-subtle)",
            "color": "var(--color-fg)",
        },
        ".ui-layout-shell-frame": {
            "height": "20rem",
            "overflow": "hidden",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-card)",
        },
        ".ui-layout-shell-frame .webcompy-app-shell": {"min-height": "0", "height": "100%"},
        ".ui-layout-nav-item": {
            "display": "block",
            "padding": "var(--space-2) 0",
            "color": "var(--color-fg)",
        },
    }


@define_component(cls=LayoutDemoStyles.root)
def LayoutDemo(context: ComponentContext[None]):
    container_size = use_state(lambda: "md")
    grid_columns = use_state(lambda: 2)
    grid_gap = use_state(lambda: "var(--space-2)")
    stack_direction = use_state(lambda: "vertical")
    stack_gap = use_state(lambda: "var(--space-2)")
    split_ratio = use_state(lambda: 0.4)
    sidebar_collapsed = use_state(lambda: False)

    def _set_container_size(size: str):
        def _handler(_e):
            container_size.value = size

        return _handler

    def _set_grid_columns(columns: int):
        def _handler(_e):
            grid_columns.value = columns

        return _handler

    def _set_grid_gap(gap: str):
        def _handler(_e):
            grid_gap.value = gap

        return _handler

    def _set_stack_direction(direction: str):
        def _handler(_e):
            stack_direction.value = direction

        return _handler

    def _set_stack_gap(gap: str):
        def _handler(_e):
            stack_gap.value = gap

        return _handler

    def _on_split_change(new_ratio: float) -> None:
        split_ratio.value = new_ratio

    def _on_sidebar_toggle(is_collapsed: bool) -> None:
        sidebar_collapsed.value = is_collapsed

    with reactive_view() as container_view:
        if container_size.value == "sm":
            container_view.set(
                Container(size="sm")[
                    div(cls="ui-layout-sample-box")["Container content constrained to the selected size."]
                ]
            )
        elif container_size.value == "md":
            container_view.set(
                Container(size="md")[
                    div(cls="ui-layout-sample-box")["Container content constrained to the selected size."]
                ]
            )
        else:
            container_view.set(
                Container(size="lg")[
                    div(cls="ui-layout-sample-box")["Container content constrained to the selected size."]
                ]
            )

    with reactive_view() as grid_view:
        if (grid_columns.value, grid_gap.value) == (2, "var(--space-2)"):
            grid_view.set(
                Grid(columns=2, gap="var(--space-2)")[
                    div(cls="ui-layout-cell")["Cell 1"],
                    div(cls="ui-layout-cell")["Cell 2"],
                    div(cls="ui-layout-cell")["Cell 3"],
                    div(cls="ui-layout-cell")["Cell 4"],
                    div(cls="ui-layout-cell")["Cell 5"],
                    div(cls="ui-layout-cell")["Cell 6"],
                ]
            )
        elif (grid_columns.value, grid_gap.value) == (2, "var(--space-4)"):
            grid_view.set(
                Grid(columns=2, gap="var(--space-4)")[
                    div(cls="ui-layout-cell")["Cell 1"],
                    div(cls="ui-layout-cell")["Cell 2"],
                    div(cls="ui-layout-cell")["Cell 3"],
                    div(cls="ui-layout-cell")["Cell 4"],
                    div(cls="ui-layout-cell")["Cell 5"],
                    div(cls="ui-layout-cell")["Cell 6"],
                ]
            )
        elif (grid_columns.value, grid_gap.value) == (3, "var(--space-2)"):
            grid_view.set(
                Grid(columns=3, gap="var(--space-2)")[
                    div(cls="ui-layout-cell")["Cell 1"],
                    div(cls="ui-layout-cell")["Cell 2"],
                    div(cls="ui-layout-cell")["Cell 3"],
                    div(cls="ui-layout-cell")["Cell 4"],
                    div(cls="ui-layout-cell")["Cell 5"],
                    div(cls="ui-layout-cell")["Cell 6"],
                ]
            )
        elif (grid_columns.value, grid_gap.value) == (3, "var(--space-4)"):
            grid_view.set(
                Grid(columns=3, gap="var(--space-4)")[
                    div(cls="ui-layout-cell")["Cell 1"],
                    div(cls="ui-layout-cell")["Cell 2"],
                    div(cls="ui-layout-cell")["Cell 3"],
                    div(cls="ui-layout-cell")["Cell 4"],
                    div(cls="ui-layout-cell")["Cell 5"],
                    div(cls="ui-layout-cell")["Cell 6"],
                ]
            )
        elif (grid_columns.value, grid_gap.value) == (4, "var(--space-2)"):
            grid_view.set(
                Grid(columns=4, gap="var(--space-2)")[
                    div(cls="ui-layout-cell")["Cell 1"],
                    div(cls="ui-layout-cell")["Cell 2"],
                    div(cls="ui-layout-cell")["Cell 3"],
                    div(cls="ui-layout-cell")["Cell 4"],
                    div(cls="ui-layout-cell")["Cell 5"],
                    div(cls="ui-layout-cell")["Cell 6"],
                ]
            )
        else:
            grid_view.set(
                Grid(columns=4, gap="var(--space-4)")[
                    div(cls="ui-layout-cell")["Cell 1"],
                    div(cls="ui-layout-cell")["Cell 2"],
                    div(cls="ui-layout-cell")["Cell 3"],
                    div(cls="ui-layout-cell")["Cell 4"],
                    div(cls="ui-layout-cell")["Cell 5"],
                    div(cls="ui-layout-cell")["Cell 6"],
                ]
            )

    with reactive_view() as stack_view:
        if (stack_direction.value, stack_gap.value) == ("vertical", "var(--space-2)"):
            stack_view.set(
                Stack(direction="vertical", gap="var(--space-2)")[
                    div(cls="ui-layout-cell")["Stack item 1"],
                    div(cls="ui-layout-cell")["Stack item 2"],
                    div(cls="ui-layout-cell")["Stack item 3"],
                ]
            )
        elif (stack_direction.value, stack_gap.value) == ("vertical", "var(--space-5)"):
            stack_view.set(
                Stack(direction="vertical", gap="var(--space-5)")[
                    div(cls="ui-layout-cell")["Stack item 1"],
                    div(cls="ui-layout-cell")["Stack item 2"],
                    div(cls="ui-layout-cell")["Stack item 3"],
                ]
            )
        elif (stack_direction.value, stack_gap.value) == ("horizontal", "var(--space-2)"):
            stack_view.set(
                Stack(direction="horizontal", gap="var(--space-2)")[
                    div(cls="ui-layout-cell")["Stack item 1"],
                    div(cls="ui-layout-cell")["Stack item 2"],
                    div(cls="ui-layout-cell")["Stack item 3"],
                ]
            )
        else:
            stack_view.set(
                Stack(direction="horizontal", gap="var(--space-5)")[
                    div(cls="ui-layout-cell")["Stack item 1"],
                    div(cls="ui-layout-cell")["Stack item 2"],
                    div(cls="ui-layout-cell")["Stack item 3"],
                ]
            )

    return div(cls="ui-layout-demo")[
        div(cls="ui-layout-section")[
            h3["Container"],
            div(cls="ui-layout-row")[
                button(
                    type="button",
                    cls=use_computed(
                        lambda value="sm": "ui-layout-switcher-active" if container_size.value == value else ""
                    ),
                    aria_pressed=use_computed(lambda value="sm": "true" if container_size.value == value else "false"),
                    on_click=_set_container_size("sm"),
                )["Small"],
                button(
                    type="button",
                    cls=use_computed(
                        lambda value="md": "ui-layout-switcher-active" if container_size.value == value else ""
                    ),
                    aria_pressed=use_computed(lambda value="md": "true" if container_size.value == value else "false"),
                    on_click=_set_container_size("md"),
                )["Medium"],
                button(
                    type="button",
                    cls=use_computed(
                        lambda value="lg": "ui-layout-switcher-active" if container_size.value == value else ""
                    ),
                    aria_pressed=use_computed(lambda value="lg": "true" if container_size.value == value else "false"),
                    on_click=_set_container_size("lg"),
                )["Large"],
                span(cls="ui-layout-readout")[use_computed(lambda: f"Container size: {container_size.value}")],
            ],
            container_view,
        ],
        div(cls="ui-layout-section")[
            h3["Grid"],
            div(cls="ui-layout-row")[
                button(
                    type="button",
                    cls=use_computed(
                        lambda value=2: "ui-layout-switcher-active" if grid_columns.value == value else ""
                    ),
                    aria_pressed=use_computed(lambda value=2: "true" if grid_columns.value == value else "false"),
                    on_click=_set_grid_columns(2),
                )["2 columns"],
                button(
                    type="button",
                    cls=use_computed(
                        lambda value=3: "ui-layout-switcher-active" if grid_columns.value == value else ""
                    ),
                    aria_pressed=use_computed(lambda value=3: "true" if grid_columns.value == value else "false"),
                    on_click=_set_grid_columns(3),
                )["3 columns"],
                button(
                    type="button",
                    cls=use_computed(
                        lambda value=4: "ui-layout-switcher-active" if grid_columns.value == value else ""
                    ),
                    aria_pressed=use_computed(lambda value=4: "true" if grid_columns.value == value else "false"),
                    on_click=_set_grid_columns(4),
                )["4 columns"],
                button(
                    type="button",
                    cls=use_computed(
                        lambda value="var(--space-2)": "ui-layout-switcher-active" if grid_gap.value == value else ""
                    ),
                    aria_pressed=use_computed(
                        lambda value="var(--space-2)": "true" if grid_gap.value == value else "false"
                    ),
                    on_click=_set_grid_gap("var(--space-2)"),
                )["Small gap"],
                button(
                    type="button",
                    cls=use_computed(
                        lambda value="var(--space-4)": "ui-layout-switcher-active" if grid_gap.value == value else ""
                    ),
                    aria_pressed=use_computed(
                        lambda value="var(--space-4)": "true" if grid_gap.value == value else "false"
                    ),
                    on_click=_set_grid_gap("var(--space-4)"),
                )["Large gap"],
                span(cls="ui-layout-readout")[
                    use_computed(
                        lambda: (
                            f"Grid: {grid_columns.value} columns, "
                            f"{'small' if grid_gap.value == 'var(--space-2)' else 'large'} gap"
                        )
                    )
                ],
            ],
            grid_view,
        ],
        div(cls="ui-layout-section")[
            h3["Stack"],
            div(cls="ui-layout-row")[
                button(
                    type="button",
                    cls=use_computed(
                        lambda value="vertical": "ui-layout-switcher-active" if stack_direction.value == value else ""
                    ),
                    aria_pressed=use_computed(
                        lambda value="vertical": "true" if stack_direction.value == value else "false"
                    ),
                    on_click=_set_stack_direction("vertical"),
                )["Vertical"],
                button(
                    type="button",
                    cls=use_computed(
                        lambda value="horizontal": "ui-layout-switcher-active" if stack_direction.value == value else ""
                    ),
                    aria_pressed=use_computed(
                        lambda value="horizontal": "true" if stack_direction.value == value else "false"
                    ),
                    on_click=_set_stack_direction("horizontal"),
                )["Horizontal"],
                button(
                    type="button",
                    cls=use_computed(
                        lambda value="var(--space-2)": "ui-layout-switcher-active" if stack_gap.value == value else ""
                    ),
                    aria_pressed=use_computed(
                        lambda value="var(--space-2)": "true" if stack_gap.value == value else "false"
                    ),
                    on_click=_set_stack_gap("var(--space-2)"),
                )["Small gap"],
                button(
                    type="button",
                    cls=use_computed(
                        lambda value="var(--space-5)": "ui-layout-switcher-active" if stack_gap.value == value else ""
                    ),
                    aria_pressed=use_computed(
                        lambda value="var(--space-5)": "true" if stack_gap.value == value else "false"
                    ),
                    on_click=_set_stack_gap("var(--space-5)"),
                )["Large gap"],
                span(cls="ui-layout-readout")[
                    use_computed(
                        lambda: (
                            f"Stack: {stack_direction.value}, "
                            f"{'small' if stack_gap.value == 'var(--space-2)' else 'large'} gap"
                        )
                    )
                ],
            ],
            stack_view,
        ],
        div(cls="ui-layout-section")[
            h3["SplitPane"],
            span(cls="ui-layout-readout")[use_computed(lambda: f"Split ratio: {round(split_ratio.value * 100)}%")],
            div(cls="ui-layout-split-frame")[
                SplitPane(
                    orientation="horizontal",
                    ratio=split_ratio,
                    min_ratio=0.1,
                    max_ratio=0.9,
                    step=0.05,
                    on_change=_on_split_change,
                )[
                    slot("first", lambda: div(cls="ui-layout-pane")["First pane"]),
                    slot("second", lambda: div(cls="ui-layout-pane")["Second pane"]),
                ]
            ],
        ],
        div(cls="ui-layout-section")[
            h3["Card"],
            Card()[
                slot("header", lambda: span["Card header"]),
                slot(lambda: p["Card body content sits between the header and footer regions."]),
                slot("footer", lambda: span["Card footer"]),
            ],
        ],
        div(cls="ui-layout-section")[
            h3["AppShell and Sidebar"],
            span(cls="ui-layout-readout")[use_computed(lambda: f"Sidebar collapsed: {sidebar_collapsed.value}")],
            div(cls="ui-layout-shell-frame")[
                AppShell()[
                    slot("header", lambda: span["AppShell header"]),
                    slot(
                        "sidebar",
                        lambda: Sidebar(
                            collapsed=sidebar_collapsed,
                            on_toggle=_on_sidebar_toggle,
                            aria_label="Preview sidebar",
                        )[
                            span(cls="ui-layout-nav-item")["Overview"],
                            span(cls="ui-layout-nav-item")["Components"],
                            span(cls="ui-layout-nav-item")["Settings"],
                        ],
                    ),
                    slot(
                        "main",
                        lambda: div[
                            p["Main region content rendered inside the AppShell main slot."],
                            p["Use the sidebar toggle to collapse the navigation region."],
                        ],
                    ),
                ]
            ],
        ],
    ]


@define_component()
async def UiLayoutPage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/ui_layout.md",
        copyable_code_blocks=True,
        heading_anchors=True,
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template(
        doc,
        context.props.path,
        extra_content=LayoutDemo(),
        before_heading_id="notes--caveats",
    )
