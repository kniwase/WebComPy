"""Overlay components documentation page."""

from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import button, div, h3, li, p, slot, span
from webcompy.router import RouterContext
from webcompy.signal import use_state
from webcompy.template import load_markdown_document
from webcompy.ui import Drawer, Dropdown, Modal, ToastHost
from webcompy.ui.composables import use_toast

from ...components.docs_page import docs_page_template


class OverlayDemoStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".overlay-demo": {"display": "grid", "gap": "var(--space-3)", "margin": "var(--space-4) 0"}
    }


@define_component(cls=OverlayDemoStyles.root)
def OverlayDemo(context: ComponentContext[None]):
    modal_open = use_state(lambda: False)
    drawer_open = use_state(lambda: False)
    dropdown_open = use_state(lambda: False)
    push, toast_state = use_toast()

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
        Dropdown(open=dropdown_open, on_close=_close_dropdown)[
            slot("trigger", lambda: span["Open Menu"]),
            slot(
                lambda: [
                    li(role="menuitem")["Item 1"],
                    li(role="menuitem")["Item 2"],
                ]
            ),
        ],
        h3["Toast"],
        button(on_click=_push_toast)["Push Toast"],
        ToastHost(toasts=toast_state.toasts, on_dismiss=toast_state.dismiss, on_remove=toast_state._remove),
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
