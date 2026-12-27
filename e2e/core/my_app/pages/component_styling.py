from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import raw as html
from webcompy.router import RouterContext


class ScopedStylePageStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".styled-text": {"color": "red", "font-weight": "bold"},
        ".media-text": {"color": "blue", "@media (max-width: 768px)": {"color": "green"}},
        ".hover-text": {"color": "purple", ":hover": {"background-color": "yellow"}},
        ".deep-text": {
            "color": "orange",
            "@media (max-width: 768px)": {"color": "cyan", ":hover": {"background-color": "pink"}},
        },
        ".combinator-text": {"color": "navy", "> span": {"font-weight": "bold"}},
        "@media (max-width: 768px)": {".top-level-media-text": {"color": "teal"}},
    }


@define_component(cls=ScopedStylePageStyles.root)
def ScopedStylePage(context: ComponentContext[RouterContext]):
    context.set_title("Scoped Style - E2E")

    return html.DIV(
        {"data-testid": "scoped-style-page"},
        html.H2({}, "Scoped Style Tests"),
        html.P({"data-testid": "styled-text", "class": "styled-text"}, "Styled text"),
        html.P({"data-testid": "media-text", "class": "media-text"}, "Media query text"),
        html.P({"data-testid": "hover-text", "class": "hover-text"}, "Hover text"),
        html.P({"data-testid": "deep-text", "class": "deep-text"}, "Deep nested text"),
        html.P({"data-testid": "combinator-text", "class": "combinator-text"}, "Combinator text"),
        html.P({"data-testid": "top-level-media-text", "class": "top-level-media-text"}, "Top-level media text"),
    )
