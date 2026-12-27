from contextlib import suppress
from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.components import ComponentContext, define_component, on_before_destroy
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import aside, button, div, nav, span
from webcompy.reactive_view import reactive_view
from webcompy.router import RouterContext, RouterLink, RouterView, use_router
from webcompy.signal import use_computed, use_state

from ..components.docs_sidebar import DocsSidebar
from ..docs_manifest import prev_next


class DocsLayoutStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".docs-layout": {
            "display": "grid",
            "grid-template-columns": "16rem minmax(0, 1fr)",
            "gap": "var(--space-6)",
            "max-width": "1400px",
            "margin": "0 auto",
            "padding": "var(--space-4) var(--space-5)",
            "align-items": "start",
        },
        ".docs-sidebar": {
            "position": "sticky",
            "top": "var(--space-4)",
            "max-height": "calc(100vh - 2rem)",
            "overflow-y": "auto",
            "overscroll-behavior": "contain",
            "padding-right": "var(--space-2)",
        },
        ".docs-sidebar-toggle": {
            "display": "none",
            "background": "none",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "padding": "var(--space-2)",
            "font-size": "var(--font-size-base)",
            "cursor": "pointer",
            "color": "var(--color-fg)",
        },
        ".docs-main": {"min-width": "0", "max-width": "100%"},
        ".docs-pager": {
            "display": "flex",
            "flex-wrap": "wrap",
            "justify-content": "space-between",
            "gap": "var(--space-4)",
            "margin-top": "var(--space-8)",
            "padding-top": "var(--space-4)",
            "border-top": "1px solid var(--color-border)",
        },
        ".docs-pager a": {"color": "var(--color-fg)", "font-weight": "600", "text-decoration": "none"},
        ".docs-pager a:hover": {"color": "var(--color-link)"},
        ".docs-pager-label": {"display": "block", "font-size": "var(--font-size-sm)", "color": "var(--color-fg-muted)"},
        "@media (max-width: 768px)": {
            ".docs-layout": {"grid-template-columns": "minmax(0, 1fr)"},
            ".docs-sidebar-toggle": {"display": "block"},
            ".docs-sidebar": {
                "position": "static",
                "display": "none",
                "max-height": "none",
                "overflow-y": "visible",
                "padding-right": "0",
            },
            ".docs-sidebar.open": {"display": "block"},
        },
    }


@define_component(cls=DocsLayoutStyles.root)
def DocsLayout(context: ComponentContext[RouterContext]):
    router = use_router()
    mobile_open = use_state(lambda: False)

    def _current_path() -> str:
        match = router.current_match.value
        return match.path if match is not None else ""

    pager = use_computed(lambda: prev_next(_current_path()))
    prev_path = use_computed(lambda: pager.value[0]["path"] if pager.value[0] else "/")
    prev_label = use_computed(lambda: pager.value[0]["label"] if pager.value[0] else "")
    next_path = use_computed(lambda: pager.value[1]["path"] if pager.value[1] else "/")
    next_label = use_computed(lambda: pager.value[1]["label"] if pager.value[1] else "")

    def _toggle_mobile(_ev):
        mobile_open.value = not mobile_open.value

    def _close_mobile(_path: str):
        mobile_open.value = False

    router.after_route_change.append(_close_mobile)

    @on_before_destroy
    def _cleanup():
        with suppress(ValueError):
            router.after_route_change.remove(_close_mobile)

    with reactive_view() as prev_view:
        if pager.value[0] is not None:
            prev_view.set(
                div(cls="docs-pager-prev")[
                    span(cls="docs-pager-label")["Previous"],
                    RouterLink(to=prev_path)[prev_label],
                ]
            )
        else:
            prev_view.set(None)

    with reactive_view() as next_view:
        if pager.value[1] is not None:
            next_view.set(
                div(cls="docs-pager-next")[
                    span(cls="docs-pager-label")["Next"],
                    RouterLink(to=next_path)[next_label],
                ]
            )
        else:
            next_view.set(None)

    return div(cls="docs-layout")[
        button(
            type="button",
            cls="docs-sidebar-toggle",
            aria_expanded=use_computed(lambda: "true" if mobile_open.value else "false"),
            aria_label="Toggle documentation sidebar",
            on_click=_toggle_mobile,
        )["Contents"],
        aside(cls=use_computed(lambda: "docs-sidebar open" if mobile_open.value else "docs-sidebar"))[DocsSidebar()],
        div(cls="docs-main")[
            RouterView(),
            nav(cls="docs-pager", aria_label="Page navigation")[
                prev_view,
                next_view,
            ],
        ],
    ]
