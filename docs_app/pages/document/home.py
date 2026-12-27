from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import code, div, h1, h2, li, p, section, slot, ul
from webcompy.router import RouterContext, RouterLink

from ...components.ui import DocsCard, DocsLink
from ...docs_manifest import DOCS_SECTIONS


class DocumentHomePageStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".docs-index": {"max-width": "1200px"},
        ".docs-index-intro": {"color": "var(--color-fg-muted)"},
        ".docs-cheat-sheet-list": {
            "margin": "var(--space-2) 0 0 0",
            "padding-left": "var(--space-5)",
            "line-height": "1.6",
        },
        ".docs-index-section": {"margin-top": "var(--space-5)"},
        ".docs-index-cards": {
            "display": "grid",
            "grid-template-columns": "repeat(auto-fill, minmax(14rem, 1fr))",
            "gap": "var(--space-4)",
            "margin-top": "var(--space-3)",
        },
    }


@define_component(cls=DocumentHomePageStyles.root)
def DocumentHomePage(context: ComponentContext[RouterContext]):
    context.set_title("Documents - WebComPy Docs")

    has_server_tooling = any(section["title"] == "Server & Tooling" for section in DOCS_SECTIONS)
    cheat_sheet = (
        (
            DocsCard(title="Operators' cheat sheet")[
                slot(
                    lambda: div(cls="docs-cheat-sheet")[
                        p["Quick operational entry points for building, configuring, embedding, and testing apps:"],
                        ul(cls="docs-cheat-sheet-list")[
                            li[
                                RouterLink(to="/documents/server/cli-reference")["CLI Reference"],
                                " — subcommands, flags, and headless browser inspection",
                            ],
                            li[
                                RouterLink(to="/documents/server/project-configuration")["Project Configuration"],
                                " — pyproject.toml dependencies, webcompy_config.py, resources, and lockfile",
                            ],
                            li[
                                RouterLink(to="/documents/server/asgi-integration")["ASGI Integration"],
                                " — embedding in FastAPI/Starlette and mounting sub-apps",
                            ],
                            li[
                                RouterLink(to="/documents/server/serving-modes")["Serving Modes"],
                                " — CDN vs local runtime/wasm, wheel bundling, and offline deploys",
                            ],
                            li[
                                RouterLink(to="/documents/server/testing")["Testing"],
                                " — TestRenderer, fake ports, ASGI helpers, and tier policy",
                            ],
                        ],
                    ]
                )
            ],
        )
        if has_server_tooling
        else ()
    )

    llm_card = DocsCard(title="For LLMs & AI Coding Agents")[
        slot(
            lambda: div(cls="docs-llm-card")[
                p["Machine-readable documentation indexes and context bundles for AI coding assistants:"],
                ul(cls="docs-cheat-sheet-list")[
                    li[
                        DocsLink(href="/llms.txt", text="/llms.txt"),
                        " — index only: overview, essential API cheat sheet, and .md links (smallest file, tens of KB)",
                    ],
                    li[
                        DocsLink(href="/llms-small.txt", text="/llms-small.txt"),
                        " — compact doc bundle (smaller alternative to llms-full.txt; inlines Getting Started, Basic Usage, and Server & Tooling, hundreds of KB)",
                    ],
                    li[
                        DocsLink(href="/llms-full.txt", text="/llms-full.txt"),
                        " — complete doc bundle: all documentation pages with runnable demo sources (~1 MB+)",
                    ],
                ],
                p[
                    "Append ",
                    code[".md"],
                    " to any documentation page URL (for example ",
                    code["/documents/basic/components.md"],
                    ") to fetch clean Markdown directly.",
                ],
            ]
        )
    ]

    return div(cls="docs-index")[
        h1["Documentation"],
        p(cls="docs-index-intro")["Guides for installing WebComPy and building your first app."],
        *cheat_sheet,
        llm_card,
        *tuple(
            section(cls="docs-index-section")[
                h2[sec["title"]],
                div(cls="docs-index-cards")[
                    tuple(
                        DocsCard(title=page["label"])[
                            slot(lambda page=page: RouterLink(to=page["path"])["Open " + page["label"]])
                        ]
                        for page in sec["pages"]
                    )
                ],
            ]
            for sec in DOCS_SECTIONS
        ),
    ]
