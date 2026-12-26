"""Low-level dictionary-based element creation and attribute key helpers."""

from __future__ import annotations

from typing import NewType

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
DomNodeRefKey = NewType("DomNodeRefKey", str)
PreserveChildrenKey = NewType("PreserveChildrenKey", str)
noderef = DomNodeRefKey(":ref")
"""Attribute key marking a ``DomNodeRef`` value that captures the element's DOM node."""
preserve_children_key = PreserveChildrenKey(":preserve_children")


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
    tag_name: HtmlTags,
    /,
    attributes: dict[str | EventKey | DomNodeRefKey, AttrValue | EventHandler | DomNodeRef],
    *children: ElementChildren,
) -> Element:
    """Create a reactive element of the given tag from an attribute mapping.

    Attribute values accept reactive signals that keep the DOM attribute in
    sync, event keys from ``event()`` attach handlers, and ``noderef``
    captures the node in a ``DomNodeRef``.

    Args:
        tag_name: HTML tag name.
        attributes: Mapping of attribute names (plus ``event()``/``noderef``
            keys) to static or reactive values.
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
            attrs[name] = value  # type: ignore[assignment]
    return Element(tag_name, attrs, events, ref, children, preserve_children=preserve)


def break_line() -> NewLine:
    """Create a line break element.

    Returns:
        A ``NewLine`` element rendering as a ``<br>`` node.

    """
    return NewLine()
