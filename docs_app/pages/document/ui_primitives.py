from typing import Any, ClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import div, h3, p, span
from webcompy.reactive_view import reactive_view
from webcompy.router import RouterContext
from webcompy.signal import use_computed, use_state
from webcompy.template import load_markdown_document
from webcompy.ui import (
    Avatar,
    Button,
    ButtonGroup,
    Chip,
    Code,
    CopyButton,
    Divider,
    DownloadButton,
    Heading,
    IconButton,
    Kbd,
    LinkButton,
    MenuButton,
    MenuItem,
    Spinner,
    Text,
    ThemeSwitch,
)
from webcompy.ui.headless import Spinner as HeadlessSpinner
from webcompy.ui.theme import use_theme

from ...components.docs_page import docs_page_template


class SpinnerShowcaseStyles(StyleSheet):
    root: ClassVar[Any] = {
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
        ".spinner-showcase-section": {"display": "grid", "gap": "var(--space-3)"},
        ".spinner-showcase h3": {"margin": "0", "font-size": "var(--font-size-base)", "color": "var(--color-fg)"},
        ".spinner-showcase-vertical": {
            "display": "flex",
            "align-items": "stretch",
            "gap": "var(--space-3)",
            "min-height": "var(--space-6)",
        },
    }


@define_component(cls=SpinnerShowcaseStyles.root)
def SpinnerShowcase(context: ComponentContext[dict]):
    button_clicks = use_state(lambda: 0)
    menu_selected = use_state(lambda: "none")
    chip_visible = use_state(lambda: True)

    try:
        theme_signal, _theme_controller = use_theme()
    except LookupError:
        theme_signal = None

    def _increment_clicks(_e):
        button_clicks.value = button_clicks.value + 1

    def _choose_menu_item(label: str) -> None:
        menu_selected.value = label

    def _remove_chip() -> None:
        chip_visible.value = False

    def _reset_chip(_e) -> None:
        chip_visible.value = True

    menu_items: list[MenuItem] = [
        {"label": "Edit", "on_select": lambda label="Edit": _choose_menu_item(label)},
        {"label": "Duplicate", "on_select": lambda label="Duplicate": _choose_menu_item(label)},
        {"label": "Delete", "on_select": lambda label="Delete": _choose_menu_item(label), "disabled": True},
    ]

    with reactive_view() as chip_view:
        if chip_visible.value:
            chip_view.set(Chip(label="Removable chip", variant="success", removable=True, on_remove=_remove_chip))
        else:
            chip_view.set(span(cls="spinner-showcase-caption")["Chip removed"])

    if theme_signal is not None:
        current_theme = theme_signal
        theme_row = div(cls="spinner-showcase-row")[
            ThemeSwitch(aria_label="Toggle theme")["Toggle theme"],
            span(cls="spinner-showcase-caption")[use_computed(lambda sig=current_theme: f"Current theme: {sig.value}")],
        ]
    else:
        theme_row = span(cls="spinner-showcase-caption")[
            "ThemeSwitch requires a theme manager provided through dependency injection."
        ]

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
        div(cls="spinner-showcase-section")[
            h3["Buttons"],
            div(cls="spinner-showcase-row")[
                Button(variant="primary", on_click=_increment_clicks)["Primary"],
                Button(variant="secondary")["Secondary"],
                Button(variant="ghost")["Ghost"],
                Button(variant="danger")["Danger"],
                Button(variant="secondary", disabled=True)["Disabled"],
                Button(variant="primary", loading=True)["Loading"],
            ],
            span(cls="spinner-showcase-caption")[use_computed(lambda: f"Primary button clicks: {button_clicks.value}")],
        ],
        div(cls="spinner-showcase-section")[
            h3["Icon buttons and groups"],
            div(cls="spinner-showcase-row")[
                IconButton(aria_label="Add a new item", variant="secondary", on_click=_increment_clicks)["+"],
                IconButton(aria_label="Remove item", variant="danger", disabled=True)["x"],
            ],
            ButtonGroup(aria_label="Demo button group")[
                Button(variant="secondary")["Left"],
                Button(variant="secondary")["Center"],
                Button(variant="secondary")["Right"],
            ],
        ],
        div(cls="spinner-showcase-section")[
            h3["Links, copy, and download"],
            div(cls="spinner-showcase-row")[
                LinkButton(href="https://example.com", external=True)["Visit example.com"],
                LinkButton(href="https://example.com", disabled=True)["Disabled link"],
            ],
            div(cls="spinner-showcase-row")[
                CopyButton(text="Sample copy text")["Copy sample text"],
                DownloadButton(
                    data="Hello from the WebComPy DownloadButton demo.\n",
                    filename="webcompy-sample.txt",
                    mime_type="text/plain",
                )["Download sample.txt"],
                DownloadButton(
                    data=b"Hello from the WebComPy DownloadButton demo.\n",
                    filename="webcompy-sample.bin",
                    mime_type="application/octet-stream",
                )["Download sample.bin"],
            ],
        ],
        div(cls="spinner-showcase-section")[
            h3["Menu button"],
            div(cls="spinner-showcase-row")[
                MenuButton(label="Choose action", aria_label="Choose action", items=menu_items),
                span(cls="spinner-showcase-caption")[
                    use_computed(lambda: f"Selected menu item: {menu_selected.value}")
                ],
            ],
        ],
        div(cls="spinner-showcase-section")[
            h3["Theme switch"],
            theme_row,
        ],
        div(cls="spinner-showcase-section")[
            Heading(level=3)["Typography"],
            Text(variant="body")["Body text gives the default reading experience for paragraphs and descriptions."],
            Heading(level=4)["Heading level 4"],
            Text(variant="muted")["Muted text supports secondary information without losing contrast."],
            Text(variant="caption")["Caption text labels figures, tables, and small print."],
            p[
                span["Run "],
                Code["use_state(lambda: False)"],
                span[" and press "],
                Kbd["Ctrl"],
                span[" + "],
                Kbd["K"],
                span[" to jump around."],
            ],
        ],
        div(cls="spinner-showcase-section")[
            h3["Avatars"],
            div(cls="spinner-showcase-row")[
                div(cls="spinner-showcase-item")[
                    Avatar(name="Ada Lovelace", size="sm"),
                    span(cls="spinner-showcase-caption")['size="sm"'],
                ],
                div(cls="spinner-showcase-item")[
                    Avatar(name="Ada Lovelace", size="md"),
                    span(cls="spinner-showcase-caption")['size="md"'],
                ],
                div(cls="spinner-showcase-item")[
                    Avatar(name="Ada Lovelace", size="lg"),
                    span(cls="spinner-showcase-caption")['size="lg"'],
                ],
            ],
        ],
        div(cls="spinner-showcase-section")[
            h3["Chips"],
            div(cls="spinner-showcase-row")[
                Chip(label="Primary", variant="primary"),
                Chip(label="Success", variant="success"),
                Chip(label="Warning", variant="warning"),
                chip_view,
                Chip(label="Disabled", variant="neutral", removable=True, disabled=True),
                Button(variant="secondary", on_click=_reset_chip)["Reset chip"],
            ],
        ],
        div(cls="spinner-showcase-section")[
            h3["Dividers"],
            span(cls="spinner-showcase-caption")["Horizontal divider"],
            Divider(orientation="horizontal"),
            div(cls="spinner-showcase-vertical")[
                span["Left"],
                Divider(orientation="vertical"),
                span["Right"],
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
