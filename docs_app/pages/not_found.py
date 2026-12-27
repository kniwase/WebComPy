from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.components import ComponentContext, define_component, on_mounted
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import div, h1, p, pre, section
from webcompy.router import RouterContext
from webcompy.signal import use_state

from ..components.ui import DocsButton


class NotFoundStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".not-found-card": {
            "max-width": "36rem",
            "margin": "var(--space-7) auto",
            "padding": "var(--space-6)",
            "background-color": "var(--color-bg-card)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "text-align": "center",
        },
        ".not-found-heading": {
            "margin": "0 0 var(--space-3) 0",
            "padding-bottom": "var(--space-2)",
            "border-bottom": "2px solid var(--color-accent)",
            "font-size": "var(--font-size-2xl)",
            "color": "var(--color-fg)",
        },
        ".not-found": {"color": "var(--color-fg-muted)"},
        ".not-found-path": {
            "display": "inline-block",
            "max-width": "100%",
            "overflow-x": "auto",
            "padding": "var(--space-2) var(--space-3)",
            "background-color": "var(--color-bg-elevated)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "color": "var(--color-fg)",
            "font-family": "var(--font-mono)",
            "font-size": "var(--font-size-sm)",
        },
        ".not-found-actions": {
            "display": "flex",
            "flex-wrap": "wrap",
            "justify-content": "center",
            "gap": "var(--space-3)",
            "margin-top": "var(--space-5)",
        },
    }


@define_component(cls=NotFoundStyles.root)
def NotFound(context: ComponentContext[RouterContext]):
    displayed_path = use_state(lambda: "")

    @on_mounted
    def _sync_path():
        displayed_path.value = context.props.path

    context.set_title("NotFound - WebComPy")

    return div(cls="page-container")[
        section(cls="not-found-card")[
            h1(cls="not-found-heading")["404 - Not Found"],
            div(cls="not-found")[
                p["The requested path does not exist:"],
                pre(cls="not-found-path")[displayed_path],
                div(cls="not-found-actions")[
                    DocsButton(text="Back to Home", to="/", variant="primary"),
                    DocsButton(
                        text="Browse Documentation",
                        to="/documents/getting-started/what-is-webcompy",
                    ),
                ],
            ],
        ]
    ]
