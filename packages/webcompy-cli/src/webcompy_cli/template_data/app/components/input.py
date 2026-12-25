"""Template text input demo component."""

from webcompy.components import ComponentContext, define_component
from webcompy.elements import DOMEvent
from webcompy.html import div, h4, input_, p
from webcompy.router import RouterContext
from webcompy.signal import use_state


@define_component()
def InOutSample(context: ComponentContext[RouterContext]):
    context.set_title("Text Input Sample - WebCompy Template")

    text = use_state(lambda: "")

    def on_input(ev: DOMEvent):
        assert ev.target is not None
        text.value = ev.target.value

    return div[
        h4["Text Input Sample"],
        p[
            "Input: ",
            input_(type="text", on_input=on_input),
        ],
        p[
            "Output: ",
            text,
        ],
    ]
