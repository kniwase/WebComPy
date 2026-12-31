"""Overlay components documentation page."""

from typing import Any, ClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import button, div, h3, li, p, slot, span
from webcompy.reactive_view import reactive_view
from webcompy.router import RouterContext
from webcompy.signal import use_computed, use_state
from webcompy.template import load_markdown_document
from webcompy.ui import Drawer, Dropdown, Modal, Popover, ToastHost, Tooltip
from webcompy.ui.composables import use_toast

from ...components.docs_page import docs_page_template


class OverlayDemoStyles(StyleSheet):
    root: ClassVar[Any] = {
        ".overlay-demo": {"display": "grid", "gap": "var(--space-3)", "margin": "var(--space-4) 0"},
        ".overlay-demo-row": {
            "display": "flex",
            "flex-wrap": "wrap",
            "gap": "var(--space-2)",
            "align-items": "center",
        },
        ".overlay-demo-readout": {"font-size": "var(--font-size-sm)", "color": "var(--color-fg-muted)"},
        ".overlay-demo-switcher-active": {
            "background-color": "var(--color-accent)",
            "border-color": "var(--color-accent)",
            "color": "var(--color-on-accent)",
        },
        ".overlay-demo-popover-panel": {
            "display": "grid",
            "gap": "var(--space-2)",
            "min-width": "12rem",
            "padding": "var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-elevated)",
            "color": "var(--color-fg)",
        },
        ".overlay-demo-trigger": {
            "display": "inline-flex",
            "align-items": "center",
            "gap": "var(--space-2)",
            "padding": "var(--space-2) var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-elevated)",
            "color": "var(--color-fg)",
            "font-size": "var(--font-size-sm)",
            "font-weight": "500",
            "cursor": "pointer",
        },
        ".overlay-demo-trigger:hover": {
            "background-color": "var(--color-bg-hover)",
            "border-color": "var(--color-accent)",
        },
        ".overlay-demo-trigger:focus-visible": {
            "outline": "2px solid var(--color-focus-ring)",
            "outline-offset": "2px",
        },
    }


@define_component(cls=OverlayDemoStyles.root)
def OverlayDemo(context: ComponentContext[None]):
    modal_open = use_state(lambda: False)
    drawer_open = use_state(lambda: False)
    dropdown_open = use_state(lambda: False)
    push, toast_state = use_toast()
    tooltip_placement = use_state(lambda: "bottom")
    popover_count = use_state(lambda: 0)

    def _open_modal(_e):
        modal_open.value = True

    def _close_modal():
        modal_open.value = False

    def _open_drawer(_e):
        drawer_open.value = True

    def _close_drawer():
        drawer_open.value = False

    def _close_dropdown():
        dropdown_open.value = False

    def _push_toast(_e):
        push("Saved successfully!", "success", 3.0)

    def _set_tooltip_placement(placement: str):
        def _handler(_e):
            tooltip_placement.value = placement

        return _handler

    def _increment_popover_counter(_e):
        popover_count.value = popover_count.value + 1

    with reactive_view() as tooltip_view:
        if tooltip_placement.value == "top":
            tooltip_view.set(
                Tooltip(content="Tooltip text shown on hover or focus.", placement="top")[
                    slot("trigger", lambda: button(type="button")["Hover or focus me"])
                ]
            )
        elif tooltip_placement.value == "left":
            tooltip_view.set(
                Tooltip(content="Tooltip text shown on hover or focus.", placement="left")[
                    slot("trigger", lambda: button(type="button")["Hover or focus me"])
                ]
            )
        elif tooltip_placement.value == "right":
            tooltip_view.set(
                Tooltip(content="Tooltip text shown on hover or focus.", placement="right")[
                    slot("trigger", lambda: button(type="button")["Hover or focus me"])
                ]
            )
        else:
            tooltip_view.set(
                Tooltip(content="Tooltip text shown on hover or focus.", placement="bottom")[
                    slot("trigger", lambda: button(type="button")["Hover or focus me"])
                ]
            )

    return div(cls="overlay-demo")[
        h3["Modal"],
        button(on_click=_open_modal)["Open Modal"],
        Modal(open=modal_open, on_close=_close_modal, aria_label="Demo modal")[
            slot(
                lambda: div[
                    p["Modal content"],
                    button(on_click=lambda _e: _close_modal())["Close"],
                ]
            )
        ],
        h3["Drawer"],
        button(on_click=_open_drawer)["Open Drawer"],
        Drawer(open=drawer_open, on_close=_close_drawer, edge="right", aria_label="Demo drawer")[
            slot(lambda: div["Drawer content"])
        ],
        h3["Dropdown"],
        Dropdown(open=dropdown_open, on_close=_close_dropdown, cls_trigger="overlay-demo-trigger")[
            slot("trigger", lambda: span["Open Menu"]),
            slot(
                lambda: [
                    li(role="menuitem", tabindex="-1")["Item 1"],
                    li(role="menuitem", tabindex="-1")["Item 2"],
                ]
            ),
        ],
        h3["Toast"],
        button(on_click=_push_toast)["Push Toast"],
        ToastHost(toasts=toast_state.toasts, on_dismiss=toast_state.dismiss, on_remove=toast_state._remove),
        h3["Tooltip"],
        div(cls="overlay-demo-row")[
            button(
                type="button",
                cls=use_computed(
                    lambda value="top": "overlay-demo-switcher-active" if tooltip_placement.value == value else ""
                ),
                aria_pressed=use_computed(lambda value="top": "true" if tooltip_placement.value == value else "false"),
                on_click=_set_tooltip_placement("top"),
            )["Top"],
            button(
                type="button",
                cls=use_computed(
                    lambda value="bottom": "overlay-demo-switcher-active" if tooltip_placement.value == value else ""
                ),
                aria_pressed=use_computed(
                    lambda value="bottom": "true" if tooltip_placement.value == value else "false"
                ),
                on_click=_set_tooltip_placement("bottom"),
            )["Bottom"],
            button(
                type="button",
                cls=use_computed(
                    lambda value="left": "overlay-demo-switcher-active" if tooltip_placement.value == value else ""
                ),
                aria_pressed=use_computed(lambda value="left": "true" if tooltip_placement.value == value else "false"),
                on_click=_set_tooltip_placement("left"),
            )["Left"],
            button(
                type="button",
                cls=use_computed(
                    lambda value="right": "overlay-demo-switcher-active" if tooltip_placement.value == value else ""
                ),
                aria_pressed=use_computed(
                    lambda value="right": "true" if tooltip_placement.value == value else "false"
                ),
                on_click=_set_tooltip_placement("right"),
            )["Right"],
            span(cls="overlay-demo-readout")[use_computed(lambda: f"Tooltip placement: {tooltip_placement.value}")],
        ],
        div(cls="overlay-demo-row")[
            tooltip_view,
            Tooltip(content="This tooltip is disabled.", disabled=True)["Disabled tooltip trigger"],
        ],
        h3["Popover"],
        Popover(aria_label="Demo popover", cls_trigger="overlay-demo-trigger")[
            slot("trigger", lambda: span["Open Popover"]),
            slot(
                lambda: div(cls="overlay-demo-popover-panel")[
                    p["Popover content"],
                    button(on_click=_increment_popover_counter)["Increment counter"],
                    span[use_computed(lambda: f"Popover counter: {popover_count.value}")],
                ]
            ),
        ],
        span(cls="overlay-demo-readout")[use_computed(lambda: f"Popover counter (page): {popover_count.value}")],
    ]


@define_component()
async def OverlayPage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/overlay.md",
        copyable_code_blocks=True,
        heading_anchors=True,
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template(
        doc,
        context.props.path,
        extra_content=OverlayDemo(),
        before_heading_id="notes--caveats",
    )
