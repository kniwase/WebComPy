from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import button, div, li, nav, ul
from webcompy.router import RouterLink
from webcompy.signal import Signal, use_computed

from ..docs_manifest import DOCS_SECTIONS, DocsPageEntry


def _render_section_items(pages: list[DocsPageEntry]):
    items = []
    current_group: str | None = None
    for page in pages:
        group = page.get("group")
        if group is not None and group != current_group:
            current_group = group
            items.append(li(cls="docs-sidebar-group", role="presentation")[current_group])
        elif group is None:
            current_group = None
        items.append(
            li[
                RouterLink(
                    to=page["path"],
                    active_class="docs-sidebar-active",
                )[page["label"]]
            ]
        )
    return tuple(items)


class DocsSidebarStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".docs-sidebar-nav": {"font-size": "var(--font-size-sm)"},
        ".docs-sidebar-section": {"margin-bottom": "var(--space-4)"},
        ".docs-sidebar-section-toggle": {
            "display": "block",
            "width": "100%",
            "text-align": "left",
            "background": "none",
            "border": "none",
            "padding": "var(--space-2)",
            "font-size": "var(--font-size-sm)",
            "font-weight": "700",
            "color": "var(--color-fg)",
            "cursor": "pointer",
            "border-radius": "var(--radius-sm)",
        },
        ".docs-sidebar-section-toggle:hover": {"background-color": "var(--color-bg-elevated)"},
        ".docs-sidebar-links": {"list-style": "none", "margin": "0", "padding": "0"},
        ".docs-sidebar-links li": {"margin": "0"},
        ".docs-sidebar-links li.docs-sidebar-group": {
            "margin-top": "var(--space-3)",
            "margin-bottom": "var(--space-1)",
            "padding": "var(--space-1) var(--space-2)",
            "font-size": "0.75rem",
            "font-weight": "600",
            "text-transform": "uppercase",
            "letter-spacing": "0.05em",
            "color": "var(--color-fg-muted)",
        },
        ".docs-sidebar-links li.docs-sidebar-group:first-child": {"margin-top": "var(--space-1)"},
        ".docs-sidebar-links a": {
            "display": "block",
            "padding": "var(--space-2)",
            "color": "var(--color-fg-muted)",
            "text-decoration": "none",
            "border-radius": "var(--radius-sm)",
        },
        ".docs-sidebar-links a:hover": {"background-color": "var(--color-bg-elevated)", "color": "var(--color-fg)"},
        ".docs-sidebar-links a.docs-sidebar-active": {
            "color": "var(--color-link)",
            "font-weight": "600",
            "background-color": "var(--color-bg-elevated)",
        },
    }


@define_component(cls=DocsSidebarStyles.root)
def DocsSidebar(_: ComponentContext[None]):
    open_states: dict[int, Signal[bool]] = {}

    def _section_state(idx: int) -> Signal[bool]:
        if idx not in open_states:
            open_states[idx] = Signal(True)
        return open_states[idx]

    def _toggle_section(idx: int, _ev):
        state = _section_state(idx)
        state.value = not state.value

    sections = tuple(
        div(cls="docs-sidebar-section")[
            button(
                type="button",
                cls="docs-sidebar-section-toggle",
                aria_expanded=use_computed(lambda idx=idx: "true" if _section_state(idx).value else "false"),
                on_click=lambda ev, idx=idx: _toggle_section(idx, ev),
            )[section["title"]],
            ul(
                cls="docs-sidebar-links",
                style=use_computed(lambda idx=idx: f"display: {'block' if _section_state(idx).value else 'none'};"),
            )[_render_section_items(section["pages"])],
        ]
        for idx, section in enumerate(DOCS_SECTIONS)
    )
    return nav(cls="docs-sidebar-nav", aria_label="Documentation navigation")[sections]
