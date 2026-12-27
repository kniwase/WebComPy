from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import Teleport, button, div, h1, h2, li, p, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import use_state


def _modal(close_handler):
    return Teleport(
        {"to": "body"},
        div(cls=["demo-modal-backdrop", TeleportDemoStyles.modal_backdrop])[
            div(cls=["demo-modal", TeleportDemoStyles.modal])[
                h2["Teleported Modal"],
                p["This modal is rendered as a direct child of <body> via Teleport."],
                button(
                    id="close-modal",
                    cls=TeleportDemoStyles.button,
                    on_click=close_handler,
                )["Close"],
            ]
        ],
    )


def _dropdown():
    return Teleport(
        {"to": "body"},
        ul(cls=["demo-dropdown", TeleportDemoStyles.dropdown])[
            li(cls=["demo-dropdown-item", TeleportDemoStyles.dropdown_item])["Dropdown Action 1"],
            li(cls=["demo-dropdown-item", TeleportDemoStyles.dropdown_item])["Dropdown Action 2"],
            li(cls=["demo-dropdown-item", TeleportDemoStyles.dropdown_item])["Dropdown Action 3"],
        ],
    )


class TeleportDemoStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        "font-family": "var(--font-sans)",
        "color": "var(--color-fg)",
        "padding": "var(--space-4)",
    }
    controls: _WCClassVar[_WCAny] = {"display": "flex", "gap": "0.5rem", "margin-top": "1rem"}
    button: _WCClassVar[_WCAny] = {
        "padding": "0.5rem 1rem",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-sm)",
        "background": "var(--color-bg-elevated)",
        "color": "var(--color-fg)",
        "cursor": "pointer",
    }
    modal_backdrop: _WCClassVar[_WCAny] = {
        "position": "fixed",
        "inset": "0",
        "background": "rgba(0, 0, 0, 0.5)",
        "display": "flex",
        "align-items": "center",
        "justify-content": "center",
        "z-index": "1000",
    }
    modal: _WCClassVar[_WCAny] = {
        "background": "var(--color-bg-card)",
        "color": "var(--color-fg)",
        "border": "1px solid var(--color-border)",
        "box-shadow": "var(--shadow-lg)",
        "padding": "var(--space-5)",
        "border-radius": "var(--radius-md)",
        "min-width": "min(20rem, calc(100vw - 2rem))",
    }
    dropdown: _WCClassVar[_WCAny] = {
        "position": "fixed",
        "top": "6rem",
        "left": "1rem",
        "z-index": "1000",
        "background": "var(--color-bg-card)",
        "color": "var(--color-fg)",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-md)",
        "box-shadow": "var(--shadow-md)",
        "list-style": "none",
        "padding": "0.5rem",
        "margin": "0",
        "min-width": "12rem",
    }
    dropdown_item: _WCClassVar[_WCAny] = {"padding": "0.25rem 0.5rem"}


@define_component("teleport-demo-app")
def TeleportDemo(_: ComponentContext[None]):
    modal_open = use_state(lambda: False)
    dropdown_open = use_state(lambda: False)

    def _toggle_modal(_ev):
        modal_open.value = not modal_open.value

    def _toggle_dropdown(_ev):
        dropdown_open.value = not dropdown_open.value

    with reactive_view() as modal_view:
        if modal_open.value:
            modal_view.set(_modal(_toggle_modal))
        else:
            modal_view.set(None)

    with reactive_view() as dropdown_view:
        if dropdown_open.value:
            dropdown_view.set(_dropdown())
        else:
            dropdown_view.set(None)

    return div(cls=["teleport-demo", TeleportDemoStyles.root])[
        h1["Teleport Demo"],
        p["The modal and the dropdown below are rendered under <body> via Teleport."],
        div(cls=["demo-controls", TeleportDemoStyles.controls])[
            button(id="open-modal", cls=TeleportDemoStyles.button, on_click=_toggle_modal)["Open Modal"],
            button(
                id="toggle-dropdown",
                cls=TeleportDemoStyles.button,
                on_click=_toggle_dropdown,
            )["Toggle Dropdown"],
        ],
        modal_view,
        dropdown_view,
    ]


app = WebComPyApp(root_component=TeleportDemo)
app.run()
