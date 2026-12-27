from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import div, span
from webcompy.router import RouterContext
from webcompy.template import load_markdown_document
from webcompy.ui import Spinner
from webcompy.ui.headless import Spinner as HeadlessSpinner

from ...components.docs_page import docs_page_template


class SpinnerShowcaseStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".spinner-showcase": {
            "display": "grid",
            "gap": "var(--space-4)",
            "margin": "var(--space-5) 0 0",
            "padding": "var(--space-4)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-card)",
        },
        ".spinner-showcase-row": {
            "display": "flex",
            "align-items": "center",
            "gap": "var(--space-5)",
            "flex-wrap": "wrap",
        },
        ".spinner-showcase-item": {"display": "flex", "align-items": "center", "gap": "var(--space-2)"},
        ".spinner-showcase-caption": {"font-size": "var(--font-size-sm)", "color": "var(--color-fg-muted)"},
    }


@define_component(cls=SpinnerShowcaseStyles.root)
def SpinnerShowcase(context: ComponentContext[dict]):
    return div(cls="spinner-showcase")[
        div(cls="spinner-showcase-row")[
            div(cls="spinner-showcase-item")[
                Spinner(label="Loading (small)", size="sm"),
                span(cls="spinner-showcase-caption")['size="sm"'],
            ],
            div(cls="spinner-showcase-item")[
                Spinner(label="Loading (medium)"),
                span(cls="spinner-showcase-caption")['size="md" (default)'],
            ],
            div(cls="spinner-showcase-item")[
                Spinner(label="Loading (large)", size="lg"),
                span(cls="spinner-showcase-caption")['size="lg"'],
            ],
        ],
        div(cls="spinner-showcase-row")[
            div(cls="spinner-showcase-item")[
                HeadlessSpinner(
                    label="Headless Spinner styled by user CSS",
                    cls="docs-headless-spinner-demo",
                ),
                span(cls="spinner-showcase-caption")["headless + cls"],
            ],
        ],
    ]


@define_component()
async def UiPrimitivesPage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/ui_primitives.md",
        copyable_code_blocks=True,
        heading_anchors=True,
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template(
        doc,
        context.props.path,
        extra_content=SpinnerShowcase(),
        before_heading_id="notes--caveats",
    )
