from typing import Any, ClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import br, div, h1, p, section, slot
from webcompy.ui.code_block import CodeBlock
from webcompy.utils import strip_multiline_text

from ..components.ui import DocsButton, DocsCard, DocsLink, DocsSection


def _code(code: str) -> str:
    """Pre-process Python triple-quoted string literal so that the leading indentation introduced by the template does not appear in the rendered output. Equivalent to the old SyntaxHighlighting wrapper's ``_strip_code`` helper."""
    return strip_multiline_text(code).strip()


class HomeContentStyles(StyleSheet):
    root: ClassVar[Any] = {
        ".page-container": {"max-width": "1200px", "margin": "0 auto", "padding": "var(--space-4)"},
        ".hero": {"text-align": "center", "padding": "var(--space-5) 0"},
        ".hero-subtitle": {"color": "var(--color-fg)", "font-size": "var(--font-size-xl)"},
        ".hero-actions": {
            "display": "flex",
            "gap": "var(--space-3)",
            "justify-content": "center",
            "margin-top": "var(--space-4)",
        },
        ".feature-cards": {
            "display": "grid",
            "grid-template-columns": "repeat(3, minmax(0, 1fr))",
            "gap": "var(--space-4)",
            "align-items": "stretch",
        },
        "@media (max-width: 1024px)": {".feature-cards": {"grid-template-columns": "repeat(2, minmax(0, 1fr))"}},
        "@media (max-width: 640px)": {".feature-cards": {"grid-template-columns": "minmax(0, 1fr)"}},
    }


@define_component(cls=HomeContentStyles.root)
def HomeContent(_: ComponentContext[None]):
    return div(cls="page-container home-page")[
        section(cls="hero")[
            h1["Build Frontend in Python"],
            p(cls="hero-subtitle")[
                "Python-native reactive apps for the browser via Pyodide — "
                "run local-first as static or single-file HTML, or pair with SSR/SSG."
            ],
            div(cls="hero-actions")[
                DocsButton(
                    text="Get Started",
                    to="/documents/getting-started/what-is-webcompy",
                    variant="primary",
                ),
                DocsButton(
                    text="View on GitHub",
                    href="https://github.com/kniwase/WebComPy",
                ),
            ],
        ],
        section(cls="feature-cards")[
            DocsCard(title="Reactive by default")[
                slot(
                    lambda: "Signals and computed values keep the DOM in sync automatically — no manual refresh calls."
                )
            ],
            DocsCard(title="Components, Router & SSR/SSG")[
                slot(
                    lambda: (
                        "Function-style components with webcompy.elements + reactive_view, "
                        "plus client routing and built-in SSR/SSG."
                    )
                )
            ],
            DocsCard(title="Flow UI")[
                slot(
                    lambda: div[
                        "Top-down imperative UI builder (webcompy.flow / @define_flow_component()) "
                        "with auto-wired signals and full interop with declarative components. ",
                        DocsLink(
                            to="/documents/basic/flow-ui",
                            text="Explore Flow UI →",
                        ),
                    ]
                )
            ],
            DocsCard(title="Accessible UI & Themes")[
                slot(
                    lambda: div[
                        "First-party headless and themed components — data tables, an inline editor, SVG charts, "
                        "forms, chat views, and overlays — with light and dark modes. ",
                        DocsLink(
                            to="/documents/ui/primitives",
                            text="Explore UI Primitives →",
                        ),
                    ]
                )
            ],
            DocsCard(title="Pyodide & Workers")[
                slot(
                    lambda: (
                        "Python in the browser via Pyodide and isolated Web Workers, "
                        "with local SQLite, IndexedDB, and CDN-backed single-file HTML export."
                    )
                )
            ],
            DocsCard(title="Smooth Migration")[
                slot(
                    lambda: div[
                        "Migrate incrementally from Jinja2 + FastAPI or port Streamlit scripts "
                        "to fine-grained signals. ",
                        DocsLink(
                            to="/documents/migration/from-jinja2-fastapi",
                            text="Jinja2 + FastAPI →",
                        ),
                        " · ",
                        DocsLink(
                            to="/documents/migration/from-streamlit",
                            text="From Streamlit →",
                        ),
                    ]
                )
            ],
        ],
        DocsSection(heading="Try it in a minute")[
            slot(
                lambda: div[
                    "Run a single script with zero config, or scaffold a full project with uv:",
                    CodeBlock(
                        lang="bash",
                        code=_code(
                            """
                            uv run webcompy run app.py                       # hot-reload dev server
                            uv run webcompy generate app.py --single-file    # emit ./app.html
                            uv run webcompy init                             # or scaffold a project
                            """
                        ),
                    ),
                    "Then define your first component:",
                    CodeBlock(
                        lang="python",
                        code=_code(
                            """
                            from webcompy.components import ComponentContext, define_component
                            from webcompy.elements import h1


                            @define_component()
                            def HomePage(context: ComponentContext[None]):
                                return h1["Hello WebComPy!"]
                            """
                        ),
                    ),
                    "Or build top-down with Flow UI:",
                    CodeBlock(
                        lang="python",
                        code=_code(
                            """
                            from webcompy.flow import FlowUI, define_flow_component


                            @define_flow_component()
                            def GreetingPanel(ui: FlowUI) -> None:
                                ui.heading("Hello Flow UI!", level=1)
                                name = ui.text_input(placeholder="Your name")
                                ui.text(name)
                            """
                        ),
                    ),
                    DocsLink(
                        to="/documents/basic/flow-ui",
                        text="Flow UI Guide →",
                    ),
                    br(),
                    DocsLink(
                        to="/documents/getting-started/installation",
                        text="Full setup → Installation",
                    ),
                    br(),
                    "Prefer Poetry? See the ",
                    DocsLink(
                        to="/documents/getting-started/installation",
                        text="Installation",
                    ),
                    " guide for the Poetry path.",
                ]
            )
        ],
    ]
