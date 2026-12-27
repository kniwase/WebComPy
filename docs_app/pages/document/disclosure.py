"""Disclosure & feedback components documentation page."""

from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import button, div, h3, input_, p, slot, span
from webcompy.router import RouterContext
from webcompy.signal import use_state
from webcompy.template import load_markdown_document
from webcompy.ui import Accordion, Alert, Badge, Card, Collapse, Progress, Skeleton, Tabs

from ...components.docs_page import docs_page_template


class DisclosureDemoStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".disclosure-demo": {"display": "grid", "gap": "var(--space-3)", "margin": "var(--space-4) 0"},
        ".disclosure-demo-row": {
            "display": "flex",
            "flex-wrap": "wrap",
            "gap": "var(--space-2)",
            "align-items": "center",
        },
        ".disclosure-demo-stack": {"display": "grid", "gap": "var(--space-2)", "flex": "1"},
        ".disclosure-demo button": {"justify-self": "start"},
    }


@define_component(cls=DisclosureDemoStyles.root)
def DisclosureDemo(context: ComponentContext[None]):
    active_tab = use_state(lambda: "a")
    collapse_open = use_state(lambda: False)
    progress_value = use_state(lambda: 35)

    def _on_collapse_toggle(is_open: bool) -> None:
        collapse_open.value = is_open

    def _bump_progress(_e):
        progress_value.value = min(100, progress_value.value + 15)

    tabs = [
        {
            "key": "a",
            "label": "Profile",
            "content": lambda: div[
                p["Profile panel — type something, switch away and back."],
                input_(type="text", placeholder="state survives switches"),
            ],
        },
        {"key": "b", "label": "Settings", "content": lambda: p["Settings panel content."]},
        {"key": "c", "label": "Advanced", "content": lambda: p["Advanced panel content."]},
    ]

    items = [
        {"key": "i1", "label": "What is WebComPy?", "content": lambda: p["A reactive Python web framework."]},
        {"key": "i2", "label": "Is it fast?", "content": lambda: p["Fast enough for docs pages."]},
        {"key": "i3", "label": "Do I need JavaScript?", "content": lambda: p["No."]},
    ]

    return div(cls="disclosure-demo")[
        h3["Tabs"],
        Tabs(tabs=tabs, active=active_tab, on_select=lambda key: setattr(active_tab, "value", key)),
        h3["Collapse"],
        Collapse(open=collapse_open, on_toggle=_on_collapse_toggle)[
            slot("trigger", lambda: span["Show the hidden section"]),
            slot(lambda: p["This content animated open through the grid-rows technique."]),
        ],
        h3["Accordion"],
        Accordion(items=items, single_open=True),
        h3["Alert"],
        Alert(variant="info")[span["Heads up — informational message."]],
        Alert(variant="success")[span["Saved successfully."]],
        Alert(variant="error", dismissable=True)[span["Something failed — dismiss me."]],
        h3["Progress"],
        Progress(value=progress_value, min=0, max=100, aria_label="Demo progress"),
        button(on_click=_bump_progress)["Bump progress"],
        Progress(indeterminate=True, aria_label="Indeterminate loading"),
        h3["Badge"],
        div(cls="disclosure-demo-row")[
            Badge(variant="neutral")["neutral"],
            Badge(variant="info")["info"],
            Badge(variant="success")["success"],
            Badge(variant="warning")["warning"],
            Badge(variant="error")["error"],
        ],
        h3["Skeleton"],
        div(cls="disclosure-demo-row")[
            Skeleton(shape="circle", width="3rem", height="3rem"),
            div(cls="disclosure-demo-stack")[
                Skeleton(shape="line", width="60%"),
                Skeleton(shape="line", width="80%"),
            ],
        ],
        h3["Card"],
        Card()[
            slot("header", lambda: span["Card title"]),
            slot(lambda: span["Promoted from the docs site's ad-hoc card."]),
            slot("footer", lambda: span["Card footer"]),
        ],
    ]


@define_component()
async def DisclosurePage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/disclosure.md",
        copyable_code_blocks=True,
        heading_anchors=True,
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template(
        doc,
        context.props.path,
        extra_content=DisclosureDemo(),
        before_heading_id="notes--caveats",
    )
