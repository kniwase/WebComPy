import os

from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.di._keys import _ROUTER_KEY
from webcompy.elements import html
from webcompy.router import RouterView
from webcompy.signal import use_computed, use_state

from ..components.navigation import DocsNavbar, Page
from ..components.ui import DocsLink
from ..docs_manifest import DOCS_SECTIONS

RELEASE_DOCS_URL = "https://webcompy.net"
_BANNER_DIV_STYLE = (
    "padding: var(--space-2) var(--space-4); "
    "background-color: var(--color-bg-elevated); "
    "border-bottom: 1px solid var(--color-border); "
    "color: var(--color-fg-muted); "
    "font-size: var(--font-size-sm); "
    "text-align: center"
)


def _dev_banner():
    return html.DIV(
        {"class": "dev-banner", "role": "note", "style": _BANNER_DIV_STYLE},
        "You are viewing the development documentation. ",
        html.A(
            {"href": RELEASE_DOCS_URL, "style": "font-weight: 600"},
            "Read the documentation for the current release",
        ),
        ".",
    )


@define_component()
def DocsRoot(_: ComponentContext[None]):
    router = inject(_ROUTER_KEY, default=None)

    def _skip_href() -> str:
        if router is None:
            return "#main-content"
        match = router.current_match.value
        if match is None:
            return "#main-content"
        path = match.path if match.path.startswith("/") else "/" + match.path
        return f"{path}#main-content"

    skip_href = use_computed(_skip_href)

    pages: list[Page] = [
        {
            "title": "Home",
            "to": "/",
        },
        {
            "title": "Documents",
            "to": "/documents",
            "groups": [
                {
                    "title": section["title"],
                    "items": [
                        {
                            "title": page["label"],
                            "to": page["path"],
                        }
                        for page in section["pages"]
                    ],
                }
                for section in DOCS_SECTIONS
            ],
        },
    ]
    is_dev_docs = use_state(lambda: os.environ.get("WEBCOMPY_DOCS_VARIANT", "") == "dev")
    return html.DIV(
        {},
        html.A({"class": "skip-link", "href": skip_href}, "Skip to main content"),
        *([_dev_banner()] if is_dev_docs.value else []),
        DocsNavbar(pages),
        html.MAIN(
            {"id": "main-content", "tabindex": "-1"},
            html.ARTICLE(
                {},
                RouterView(),
            ),
        ),
        html.FOOTER(
            {"class": "footer-strip"},
            DocsLink(
                {
                    "href": "https://github.com/kniwase/WebComPy",
                    "text": "Source Code",
                }
            ),
            DocsLink(
                {
                    "href": "https://github.com/kniwase/WebComPy/discussions",
                    "text": "Discussions",
                }
            ),
            DocsLink(
                {
                    "href": "/llms.txt",
                    "text": "llms.txt",
                }
            ),
            html.SPAN(
                {"class": "footer-note"},
                "WebComPy is developed in the open — discussions and pull requests are welcome.",
            ),
        ),
    )


DocsRoot.scoped_style = {
    ".skip-link": {
        "position": "fixed",
        "top": "var(--space-3)",
        "left": "var(--space-3)",
        "z-index": "2000",
        "padding": "var(--space-2) var(--space-4)",
        "background-color": "var(--color-accent)",
        "color": "var(--color-on-accent)",
        "border-radius": "var(--radius-sm)",
        "font-weight": "600",
        "text-decoration": "none",
        "transform": "translateY(-200%)",
        "transition": "transform 0.15s ease",
    },
    ".skip-link:focus": {
        "transform": "translateY(0)",
        "outline": "2px solid var(--color-fg)",
        "outline-offset": "2px",
    },
    ".skip-link:focus-visible": {
        "transform": "translateY(0)",
        "outline": "2px solid var(--color-fg)",
        "outline-offset": "2px",
    },
}
