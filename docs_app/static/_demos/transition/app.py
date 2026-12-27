from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import Transition, button, div, h1, p
from webcompy.signal import use_state


class TransitionDemoStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".transition-demo": {
            "font-family": "var(--font-sans)",
            "color": "var(--color-fg)",
            "padding": "var(--space-4)",
        },
        ".demo-controls": {"display": "flex", "gap": "0.5rem", "margin-top": "1rem"},
        ".demo-controls button": {
            "padding": "0.5rem 1rem",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "background": "var(--color-bg-elevated)",
            "color": "var(--color-fg)",
            "cursor": "pointer",
        },
        ".demo-fade-box": {
            "margin-top": "1rem",
            "padding": "1rem",
            "background": "color-mix(in srgb, var(--color-danger) 15%, var(--color-bg-card))",
            "border": "1px solid var(--color-danger)",
            "border-radius": "var(--radius-md)",
            "color": "var(--color-fg)",
            "transition": "opacity 400ms ease",
        },
        ".fade-enter-from": {"opacity": "0"},
        ".fade-enter-active": {"transition": "opacity 400ms ease"},
        ".fade-enter-to": {"opacity": "1"},
        ".fade-leave-from": {"opacity": "1"},
        ".fade-leave-active": {"transition": "opacity 400ms ease"},
        ".fade-leave-to": {"opacity": "0"},
        ".demo-slide-box": {
            "margin-top": "1rem",
            "padding": "1rem",
            "background": "color-mix(in srgb, var(--color-accent) 15%, var(--color-bg-card))",
            "border": "1px solid var(--color-accent)",
            "border-radius": "var(--radius-md)",
            "color": "var(--color-fg)",
            "transform": "translateX(0)",
        },
        ".slide-enter-from": {"transform": "translateX(100%)"},
        ".slide-enter-active": {"transition": "transform 400ms ease"},
        ".slide-enter-to": {"transform": "translateX(0)"},
        ".slide-leave-from": {"transform": "translateX(0)"},
        ".slide-leave-active": {"transition": "transform 400ms ease"},
        ".slide-leave-to": {"transform": "translateX(-100%)"},
    }


@define_component("transition-demo-app", cls=TransitionDemoStyles.root)
def TransitionDemo(_: ComponentContext[None]):
    fade_visible = use_state(lambda: False)
    slide_visible = use_state(lambda: False)

    def _toggle_fade(_ev):
        fade_visible.value = not fade_visible.value

    def _toggle_slide(_ev):
        slide_visible.value = not slide_visible.value

    return div(cls="transition-demo")[
        h1["Transition Demo"],
        p["Show and hide content; the CSS classes are driven by WebComPy."],
        div(cls="demo-controls")[
            button(id="toggle-fade", on_click=_toggle_fade)["Toggle Fade"],
            button(id="toggle-slide", on_click=_toggle_slide)["Toggle Slide"],
        ],
        Transition(
            {"name": "fade"},
            lambda: div(cls="demo-fade-box")["Fade content"] if fade_visible.value else None,
        ),
        Transition(
            {"name": "slide"},
            lambda: div(cls="demo-slide-box")["Slide content"] if slide_visible.value else None,
        ),
    ]


app = WebComPyApp(root_component=TransitionDemo)
app.run()
