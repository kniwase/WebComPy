"""Navigation components documentation page."""

from typing import Any, ClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import button, div, h3, p, span
from webcompy.reactive_view import reactive_view
from webcompy.router import RouterContext
from webcompy.signal import use_computed, use_state
from webcompy.template import load_markdown_document
from webcompy.ui import (
    Breadcrumb,
    BreadcrumbItem,
    Pagination,
    Stepper,
    StepperStep,
    TreeNode,
    TreeView,
)

from ...components.docs_page import docs_page_template


class NavigationDemoStyles(StyleSheet):
    root: ClassVar[Any] = {
        ".ui-navigation-demo": {"display": "grid", "gap": "var(--space-3)", "margin": "var(--space-4) 0"},
        ".ui-navigation-demo-panel": {
            "display": "grid",
            "gap": "var(--space-2)",
            "padding": "var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-card)",
        },
        ".ui-navigation-demo-row": {
            "display": "flex",
            "flex-wrap": "wrap",
            "gap": "var(--space-2)",
            "align-items": "center",
        },
        ".ui-navigation-demo-readout": {
            "font-size": "var(--font-size-sm)",
            "color": "var(--color-fg-muted)",
            "margin": "0",
        },
    }


@define_component(cls=NavigationDemoStyles.root)
def NavigationDemo(context: ComponentContext[None]):
    breadcrumb_path = use_state(lambda: "#navigation")

    def _on_navigate(path: str) -> None:
        breadcrumb_path.value = path

    breadcrumb_items: list[BreadcrumbItem] = [
        {"label": "Home", "href": "#home"},
        {"label": "Documents", "href": "#documents"},
        {"label": "UI Library", "href": "#ui-library"},
        {"label": "Navigation", "href": "#navigation"},
    ]

    pagination_page = use_state(lambda: 1)
    all_items: list[str] = [f"Item {index:03d}" for index in range(1, 97)]
    visible_items = use_computed(lambda: all_items[(pagination_page.value - 1) * 8 : pagination_page.value * 8])

    def _on_page_change(new_page: int) -> None:
        pagination_page.value = new_page

    active_step = use_state(lambda: 0)
    step_labels: list[str] = ["Account", "Profile", "Review", "Done"]
    stepper_steps: list[StepperStep] = [
        {"label": "Account", "description": "Create your account"},
        {"label": "Profile", "description": "Add profile details"},
        {"label": "Review", "description": "Confirm your choices"},
        {"label": "Done", "description": "Finish setup"},
    ]

    def _on_step_click(index: Any) -> None:
        active_step.value = int(index)

    def _previous_step(_e: Any) -> None:
        active_step.value = max(0, active_step.value - 1)

    def _next_step(_e: Any) -> None:
        active_step.value = min(3, active_step.value + 1)

    tree_selected = use_state(lambda: "src-app")
    tree_expanded = use_state(lambda: ["src", "docs"])
    tree_items: list[TreeNode] = [
        {
            "id": "src",
            "label": "src/",
            "children": [
                {"id": "src-app", "label": "app.py"},
                {"id": "src-main", "label": "main.py"},
            ],
        },
        {
            "id": "docs",
            "label": "docs/",
            "children": [
                {"id": "docs-readme", "label": "README.md"},
                {
                    "id": "docs-guide",
                    "label": "guide.md",
                    "children": [{"id": "docs-guide-intro", "label": "intro.md"}],
                },
            ],
        },
        {"id": "tests", "label": "tests/"},
    ]

    def _on_tree_select(node_id: str) -> None:
        tree_selected.value = node_id

    def _on_tree_expand(values: Any) -> None:
        tree_expanded.value = [str(value) for value in values]

    with reactive_view() as breadcrumb_view:
        breadcrumb_view.set(p(cls="ui-navigation-demo-readout")[f"Active path: {breadcrumb_path.value}"])

    with reactive_view() as pagination_view:
        pagination_view.set(
            div(cls="ui-navigation-demo-panel")[
                p(cls="ui-navigation-demo-readout")[
                    f"Showing items {(pagination_page.value - 1) * 8 + 1}-{pagination_page.value * 8} "
                    f"of {len(all_items)} — page {pagination_page.value} of 12"
                ],
                div(cls="ui-navigation-demo-row")[[span(key=item)[item] for item in visible_items.value]],
            ]
        )

    with reactive_view() as stepper_view:
        stepper_view.set(
            p(cls="ui-navigation-demo-readout")[
                f"Current step {active_step.value + 1} of 4 — {step_labels[active_step.value]}"
            ]
        )

    with reactive_view() as tree_view:
        tree_view.set(
            p(cls="ui-navigation-demo-readout")[
                f"Selected node: {tree_selected.value or 'none'} · Expanded branches: {len(tree_expanded.value)}"
            ]
        )

    return div(cls="ui-navigation-demo")[
        h3["Breadcrumb"],
        Breadcrumb(
            items=breadcrumb_items,
            separator="/",
            aria_label="Demo breadcrumb",
            on_navigate=_on_navigate,
        ),
        breadcrumb_view,
        h3["Pagination"],
        Pagination(
            page=pagination_page,
            total_pages=12,
            sibling_count=1,
            on_page_change=_on_page_change,
        ),
        pagination_view,
        h3["Stepper"],
        Stepper(
            steps=stepper_steps,
            active=active_step,
            on_step_click=_on_step_click,
            aria_label="Demo stepper",
        ),
        div(cls="ui-navigation-demo-row")[
            button(on_click=_previous_step)["Previous step"],
            button(on_click=_next_step)["Next step"],
        ],
        stepper_view,
        h3["TreeView"],
        div(cls="ui-navigation-demo-panel")[
            TreeView(
                items=tree_items,
                selected=tree_selected,
                expanded=tree_expanded,
                on_select=_on_tree_select,
                on_expand_change=_on_tree_expand,
                aria_label="Demo file tree",
            )
        ],
        tree_view,
        p(cls="ui-navigation-demo-readout")[
            "Focus a tree node and use Arrow keys to move, ArrowRight to expand, "
            "ArrowLeft to collapse, and Enter or Space to select."
        ],
    ]


@define_component()
async def UiNavigationPage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/ui_navigation.md",
        copyable_code_blocks=True,
        heading_anchors=True,
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template(
        doc,
        context.props.path,
        extra_content=NavigationDemo(),
        before_heading_id="notes--caveats",
    )
