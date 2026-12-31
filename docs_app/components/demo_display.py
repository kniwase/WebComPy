from typing import Any, ClassVar, NotRequired, TypedDict

from webcompy.aio import AsyncWrapper
from webcompy.ajax import HttpClient
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import a, div, h2, iframe, slot
from webcompy.signal import use_state
from webcompy.ui.code_block import CodeBlock
from webcompy.utils import strip_multiline_text

from .ui import DocsCard


class DemoComponentProps(TypedDict):
    title: str
    app_name: str
    demo_path: str
    peer_demo: NotRequired[bool]
    new_tab_href: NotRequired[str]


def _demo_iframe(app_name: str, title: str):
    return iframe(
        cls="demo-iframe",
        title=title,
        src=f"/_demos/standard.html?app={app_name}",
        data_demo_auto_resize="true",
    )


class DemoDisplayStyles(StyleSheet):
    root: ClassVar[Any] = {
        ".demo-display-root": {"padding-top": "var(--space-3)"},
        ".demo-display-title": {
            "padding-bottom": "var(--space-2)",
            "border-bottom": "1px solid var(--color-border)",
            "margin-bottom": "var(--space-4)",
            "font-size": "var(--font-size-xl)",
            "font-weight": "600",
            "color": "var(--color-fg)",
        },
    }


@define_component(cls=DemoDisplayStyles.root)
def DemoDisplay(context: ComponentContext[DemoComponentProps]):
    source_code = use_state(lambda: "")

    @AsyncWrapper()
    async def load():
        if source_code.value and not source_code.value.startswith("# Failed"):
            return
        try:
            res = await HttpClient.get(context.props["demo_path"])
            if res.ok:
                raw_text = res.text or (res.content.decode("utf-8", errors="replace") if res.content else "")
                source_code.value = strip_multiline_text(raw_text).strip()
            else:
                source_code.value = f"# Failed to load {context.props['demo_path']}"
        except Exception:
            source_code.value = f"# Failed to load {context.props['demo_path']}"

    @context.on_after_rendering
    def _():
        load()

    def _render_demo_body():
        app_name = context.props["app_name"]
        if not context.props.get("peer_demo"):
            return _demo_iframe(app_name, context.props["title"])
        actions = ()
        new_tab_href = context.props.get("new_tab_href")
        if new_tab_href:
            actions = (
                div(cls="demo-peer-actions")[
                    a(
                        cls="demo-new-tab-link",
                        href=new_tab_href,
                        target="_blank",
                        rel="noopener noreferrer",
                    )["Open demo in new tab"]
                ],
            )
        return div(cls="demo-peer-container")[
            div(cls="demo-peer-grid")[
                div(cls="demo-peer-pane")[
                    div(cls="demo-peer-label")["Window A"],
                    _demo_iframe(app_name, "Window A"),
                ],
                div(cls="demo-peer-pane")[
                    div(cls="demo-peer-label")["Window B"],
                    _demo_iframe(app_name, "Window B"),
                ],
            ],
            *actions,
        ]

    return div(cls="demo-display-root")[
        h2(cls="demo-display-title")[context.props["title"]],
        DocsCard(title="Demo")[slot(_render_demo_body)],
        DocsCard(title="Code")[slot(lambda: CodeBlock(code=source_code, lang="python", copyable=True))],
    ]
