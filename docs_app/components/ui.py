from typing import Any, TypedDict
from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import a, button, code, div, h2, section, slot
from webcompy.router import RouterLink
from webcompy.ui import Card


class InlineCodeProps(TypedDict, total=False):
    text: str


class InlineCodeStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".ui-inline-code": {
            "font-family": "var(--font-mono)",
            "font-size": "0.9em",
            "padding": "0.15em 0.4em",
            "background-color": "var(--color-bg-code)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "color": "var(--color-fg)",
        }
    }


@define_component(cls=InlineCodeStyles.root)
def InlineCode(context: ComponentContext[InlineCodeProps]):
    return code(cls="ui-inline-code")[context.props.get("text", "")]


class CardProps(TypedDict, total=False):
    title: str


class DocsCardStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {".ui-card": {"margin": "var(--space-5) 0"}}


@define_component(cls=DocsCardStyles.root)
def DocsCard(context: ComponentContext[CardProps]):
    title = context.props.get("title")
    if title:
        return div(cls="ui-card")[
            Card()[
                slot("header", lambda: title),
                slot(lambda: context.slots("default")),
            ]
        ]
    return div(cls="ui-card")[Card()[slot(lambda: context.slots("default"))]]


class SectionProps(TypedDict, total=False):
    heading: str


class DocsSectionStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".ui-section": {
            "margin": "var(--space-5) auto",
            "padding": "var(--space-4) var(--space-5)",
            "background-color": "var(--color-bg-card)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
        },
        ".ui-section-heading": {
            "padding-bottom": "var(--space-2)",
            "border-bottom": "2px solid var(--color-accent)",
            "font-size": "var(--font-size-xl)",
            "font-weight": "600",
            "color": "var(--color-fg)",
            "margin-top": "0",
        },
        ".ui-section-body": {"margin-top": "var(--space-3)", "color": "var(--color-fg)"},
    }


@define_component(cls=DocsSectionStyles.root)
def DocsSection(context: ComponentContext[SectionProps]):
    return section(cls="ui-section")[
        h2(cls="ui-section-heading")[context.props.get("heading", "")],
        div(cls="ui-section-body")[context.slots("default")],
    ]


class LinkProps(TypedDict, total=False):
    href: str
    to: str
    text: str


class DocsLinkStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".ui-link": {"color": "var(--color-link)", "text-decoration": "none", "transition": "color 0.15s ease"},
        ".ui-link:hover": {"color": "var(--color-link-hover)", "text-decoration": "underline"},
    }


@define_component(cls=DocsLinkStyles.root)
def DocsLink(context: ComponentContext[LinkProps]):
    props = context.props
    if "to" in props:
        return RouterLink(
            to=props["to"],
            attrs={"class": "ui-link"},
            active_class="",
        )[props.get("text", "")]
    return a(cls="ui-link", href=props.get("href", "#"))[props.get("text", "")]


class ButtonProps(TypedDict, total=False):
    text: str
    href: str
    to: str
    variant: str
    aria_label: str
    role: str
    aria_checked: str
    aria_expanded: str
    aria_controls: str
    type: str
    onclick: object


class DocsButtonStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".ui-button": {
            "display": "inline-block",
            "padding": "var(--space-2) var(--space-4)",
            "font-size": "var(--font-size-base)",
            "font-weight": "500",
            "font-family": "var(--font-sans)",
            "color": "var(--color-fg)",
            "background-color": "var(--color-bg-elevated)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "cursor": "pointer",
            "text-decoration": "none",
            "text-align": "center",
            "line-height": "1.2",
            "transition": "background-color 0.15s ease, border-color 0.15s ease",
        },
        ".ui-button:hover": {"background-color": "var(--color-bg-card)", "border-color": "var(--color-accent)"},
        ".ui-button-primary": {
            "color": "var(--color-on-accent)",
            "background-color": "var(--color-accent)",
            "border-color": "var(--color-accent)",
        },
        ".ui-button-primary:hover": {"filter": "brightness(0.92)"},
        ".ui-button-danger": {
            "color": "#ffffff",
            "background-color": "var(--color-danger)",
            "border-color": "var(--color-danger)",
        },
        ".ui-button-danger:hover": {"filter": "brightness(0.9)"},
    }


@define_component(cls=DocsButtonStyles.root)
def DocsButton(context: ComponentContext[ButtonProps]):
    props = context.props
    variant = props.get("variant", "default")
    classes = "ui-button" + (f" ui-button-{variant}" if variant != "default" else "")

    kwargs: dict[str, Any] = {"cls": classes}
    link_attrs: dict[str, Any] = {"class": classes}

    if "href" in props:
        kwargs["href"] = props["href"]
    if "aria_label" in props:
        kwargs["aria_label"] = props["aria_label"]
        link_attrs["aria-label"] = props["aria_label"]
    if "role" in props:
        kwargs["role"] = props["role"]
        link_attrs["role"] = props["role"]
    if "aria_checked" in props:
        kwargs["aria_checked"] = props["aria_checked"]
        link_attrs["aria-checked"] = props["aria_checked"]
    if "aria_expanded" in props:
        kwargs["aria_expanded"] = props["aria_expanded"]
        link_attrs["aria-expanded"] = props["aria_expanded"]
    if "aria_controls" in props:
        kwargs["aria_controls"] = props["aria_controls"]
        link_attrs["aria-controls"] = props["aria_controls"]
    if "onclick" in props:
        kwargs["on_click"] = props["onclick"]

    if "to" in props:
        return RouterLink(
            to=props["to"],
            attrs=link_attrs,
            active_class="",
        )[props.get("text", "")]
    label = props.get("text", "")
    if "href" in props:
        return a(**kwargs)[label]
    kwargs["type"] = props.get("type", "button")
    return button(**kwargs)[label]
