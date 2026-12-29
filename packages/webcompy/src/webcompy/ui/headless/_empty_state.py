"""Headless EmptyState component rendering a fallback placeholder."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue, switch
from webcompy.elements.raw import create_element
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["EmptyState", "EmptyStateProps"]


class EmptyStateProps(TypedDict, total=False):
    """Props accepted by the headless ``EmptyState`` component."""

    title: str | SignalBase[Any]
    description: str | SignalBase[Any]
    cls: ClassValue
    cls_icon: ClassValue
    cls_title: ClassValue
    cls_description: ClassValue
    cls_action: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-empty-state"
_ICON_CLASS = "webcompy-headless-empty-state-icon"
_TITLE_CLASS = "webcompy-headless-empty-state-title"
_DESCRIPTION_CLASS = "webcompy-headless-empty-state-description"
_ACTION_CLASS = "webcompy-headless-empty-state-action"


def _unwrap(raw: Any, default: Any = None) -> Any:
    """Return the current value of ``raw``, unwrapping signals.

    Args:
        raw: Plain value or ``SignalBase`` to read.
        default: Value returned when the unwrapped value is ``None``.

    Returns:
        The unwrapped value, or ``default`` when it is ``None``.

    """
    value = raw.value if isinstance(raw, SignalBase) else raw
    return default if value is None else value


def _read_text(raw: Any) -> str:
    """Read a text prop as a display string.

    Args:
        raw: Plain value or ``SignalBase`` holding the text.

    Returns:
        The text, or ``""`` when the unwrapped value is ``None``.

    """
    value = _unwrap(raw, None)
    return "" if value is None else str(value)


def _slot_children(content: Any) -> list[Any]:
    """Normalize slot content into a children list.

    Args:
        content: Slot content (single node, list/tuple, or ``None``).

    Returns:
        The content as a flat children list.

    """
    if content is None:
        return []
    if isinstance(content, (list, tuple)):
        return list(content)
    return [content]


@define_component(custom_element_name="headless-empty-state")
def EmptyState(context: ComponentContext[EmptyStateProps]) -> Any:
    """Render an empty-state placeholder with icon, text, and action areas.

    The ``icon``, ``title``, ``description``, and ``action`` slots
    render their content when supplied; the ``title`` and
    ``description`` props act as fallbacks for the matching slots, and
    a supplied slot overrides its prop. A region element renders only
    when its slot or fallback prop supplies content; a signal
    ``title`` or ``description`` region appears and disappears
    reactively as its text becomes non-empty or empty. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the empty-state props plus
            the ``cls``, ``cls_icon``, ``cls_title``,
            ``cls_description``, and ``cls_action`` props and the
            ``icon``, ``title``, ``description``, and ``action`` slots.

    Returns:
        The rendered headless empty-state element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)

    regions: list[tuple[str, str, ClassValue]] = [
        ("icon", _ICON_CLASS, props.get("cls_icon", None)),
        ("title", _TITLE_CLASS, props.get("cls_title", None)),
        ("description", _DESCRIPTION_CLASS, props.get("cls_description", None)),
        ("action", _ACTION_CLASS, props.get("cls_action", None)),
    ]

    children: list[Any] = []
    for name, framework_class, part_cls in regions:
        slot_content = context.slots(name, fallback=lambda: None)
        if slot_content is not None:
            children.append(
                create_element(
                    "div",
                    {"class": cls_attr(framework_class, part_cls)},
                    *_slot_children(slot_content),
                )
            )
            continue
        if name in ("title", "description"):
            raw = props.get(name)
            if isinstance(raw, SignalBase):

                def _make_text_region(
                    r: Any = raw,
                    region_class: str = framework_class,
                    region_cls: ClassValue = part_cls,
                ) -> Any:
                    """Build the text region for the current signal value."""
                    return create_element(
                        "div",
                        {"class": cls_attr(region_class, region_cls)},
                        use_computed(lambda value=r: _read_text(value)),
                    )

                has_text = use_computed(lambda r=raw: _read_text(r) != "")
                children.append(switch({"case": has_text, "generator": _make_text_region}))
            elif raw is not None and _unwrap(raw, None) is not None:
                children.append(
                    create_element(
                        "div",
                        {"class": cls_attr(framework_class, part_cls)},
                        use_computed(lambda r=raw: _read_text(r)),
                    )
                )

    return create_element(
        "div",
        {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        *children,
    )
