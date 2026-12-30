"""Low-level dictionary-based element creation and attribute key helpers."""

from __future__ import annotations

from collections.abc import Mapping
from typing import NewType, cast

from webcompy.elements.typealias._element_property import (
    AttrValue,
    ElementChildren,
    EventHandler,
)
from webcompy.elements.typealias._html_tag_names import HtmlTags
from webcompy.elements.types._element import Element
from webcompy.elements.types._refference import DomNodeRef
from webcompy.elements.types._text import NewLine

EventKey = NewType("EventKey", str)
"""Attribute dictionary key type identifying an event handler binding."""
DomNodeRefKey = NewType("DomNodeRefKey", str)
"""Attribute dictionary key type identifying a ``DomNodeRef`` binding."""
PreserveChildrenKey = NewType("PreserveChildrenKey", str)
"""Attribute dictionary key type controlling child DOM preservation during hydration."""
noderef = DomNodeRefKey(":ref")
"""Attribute key marking a ``DomNodeRef`` value that captures the element's DOM node."""
preserve_children_key = PreserveChildrenKey(":preserve_children")
"""Attribute key toggling child DOM preservation during hydration when set to a ``bool``."""


def event(event_name: str) -> EventKey:
    """Return an attribute key binding an event handler for ``event_name``.

    Use the returned key in a ``create_element`` or uppercase tag factory
    attribute mapping with a callable value to attach a listener for the named
    DOM event, including custom hyphenated or namespaced events.

    Args:
        event_name: DOM event name such as ``click``, ``input``, or ``sl-change``.

    Returns:
        Attribute key that routes the corresponding value as an event handler.

    """
    return EventKey(f"@{event_name}")


def create_element(
    tag_name: HtmlTags | str,
    /,
    attributes: Mapping[
        str | EventKey | DomNodeRefKey | PreserveChildrenKey, AttrValue | EventHandler | DomNodeRef | None
    ],
    *children: ElementChildren,
) -> Element:
    """Create a reactive element of the given tag from an attribute mapping.

    Attribute values accept reactive signals that keep the DOM attribute in
    sync, event keys from ``event()`` attach handlers, ``noderef`` captures
    the node in a ``DomNodeRef``, and ``preserve_children_key`` preserves
    externally managed child DOM nodes during hydration.

    Args:
        tag_name: HTML, SVG, or MathML tag name.
        attributes: Mapping of attribute names (plus ``event()``, ``noderef``,
            and ``preserve_children_key`` keys) to static, reactive, or ``None`` values.
        *children: Child elements, strings, or reactive values.

    Returns:
        The configured ``Element`` node.

    """
    attrs: dict[str, AttrValue] = {}
    events: dict[str, EventHandler] = {}
    ref: DomNodeRef | None = None
    preserve = False
    for name, value in attributes.items():
        if isinstance(value, DomNodeRef):
            if name == ":ref":
                ref = value
        elif isinstance(value, bool) and name == ":preserve_children":
            preserve = value
        elif name.startswith("@") and callable(value):
            events[name[1:]] = value
        else:
            attrs[name] = cast("AttrValue", value)
    return Element(tag_name, attrs, events, ref, children, preserve_children=preserve)


def break_line() -> NewLine:
    """Create a line break element.

    Returns:
        A ``NewLine`` element rendering as a ``<br>`` node.

    """
    return NewLine()
