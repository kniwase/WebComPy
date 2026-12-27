"""Template FizzBuzz demo component."""

from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.components import (
    ComponentContext,
    define_component,
    on_before_rendering,
)
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import DOMEvent, button, div, h2, li, p, ul
from webcompy.reactive_view import reactive_view
from webcompy.router import RouterContext
from webcompy.signal import Signal, use_computed, use_state


class FizzbuzzListStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        "ul": {"border": "dashed 2px #668ad8", "background": "#f1f8ff", "padding": "0.5em 0.5em 0.5em 2em"},
        "ul > li:nth-child(3n)": {"color": "red"},
        "ul > li:nth-child(5n)": {"color": "blue"},
        "ul > li:nth-child(15n)": {"color": "purple"},
    }


@define_component(cls=FizzbuzzListStyles.root)
def FizzbuzzList(context: ComponentContext[Signal[int]]):
    @use_computed
    def numbers():
        items: list[str] = []
        for n in range(1, context.props.value + 1):
            if n % 15 == 0:
                items.append("FizzBuzz")
            elif n % 5 == 0:
                items.append("Fizz")
            elif n % 3 == 0:
                items.append("Buzz")
            else:
                items.append(str(n))
        return items

    with reactive_view:
        return div[ul[[li[s] for s in numbers.value]]]


@define_component()
def FizzbuzzPage(context: ComponentContext[RouterContext]):
    context.set_title("FizzBuzz - WebComPy Template")

    opened = use_state(lambda: True)
    count = use_state(lambda: 10)

    @use_computed
    def toggle_button_text():
        return "Hide" if opened.value else "Open"

    @on_before_rendering
    def reset_count():
        count.value = 10

    def add(ev: DOMEvent):
        count.value += 1

    def pop(ev: DOMEvent):
        if count.value > 0:
            count.value -= 1

    def toggle(ev: DOMEvent):
        opened.value = not opened.value

    with reactive_view() as list_view:
        if opened.value:
            list_view.set(FizzbuzzList(count))
        else:
            list_view.set(div["FizzBuzz Hidden"])

    return div[
        h2["FizzBuzz"],
        p[
            button(on_click=toggle)[toggle_button_text],
            button(on_click=add)["Add"],
            button(on_click=pop)["Pop"],
        ],
        p["Count: ", count],
        list_view,
    ]
