"""Headless Breadcrumb component rendering a semantic navigation trail."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue, repeat
from webcompy.elements.raw import create_element, event
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._url_utils import sanitize_safe_url

__all__ = ["Breadcrumb", "BreadcrumbItem", "BreadcrumbProps"]


class BreadcrumbItem(TypedDict, total=False):
    """One item entry accepted by the headless ``Breadcrumb`` component."""

    label: str
    href: str
    on_click: Callable[[], None]


class BreadcrumbProps(TypedDict, total=False):
    """Props accepted by the headless ``Breadcrumb`` component."""

    items: Sequence[BreadcrumbItem] | SignalBase[Any]
    separator: str
    aria_label: str
    on_navigate: Callable[[str], None]
    cls: ClassValue
    cls_list: ClassValue
    cls_item: ClassValue
    cls_link: ClassValue
    cls_current: ClassValue
    cls_separator: ClassValue


_ROOT_CLASS = "webcompy-headless-breadcrumb"
_LIST_CLASS = "webcompy-headless-breadcrumb-list"
_ITEM_CLASS = "webcompy-headless-breadcrumb-item"
_LINK_CLASS = "webcompy-headless-breadcrumb-link"
_CURRENT_CLASS = "webcompy-headless-breadcrumb-current"
_SEPARATOR_CLASS = "webcompy-headless-breadcrumb-separator"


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


def _normalize_items(raw: Any) -> list[dict[str, Any]]:
    """Normalize breadcrumb entries into enriched item mappings.

    Args:
        raw: Plain sequence, signal holding a sequence, or ``None``.

    Returns:
        Normalized items carrying label, safe href, click callback,
        index, and total count.

    """
    value = _unwrap(raw, None)
    if value is None or isinstance(value, (str, bytes)):
        return []
    try:
        entries = list(value)
    except TypeError:
        return []
    total = len(entries)
    normalized: list[dict[str, Any]] = []
    for index, entry in enumerate(entries):
        if isinstance(entry, Mapping):
            raw_label = _unwrap(entry.get("label"), None)
            label = "" if raw_label is None else str(raw_label)
            if not label:
                raw_href_label = _unwrap(entry.get("href"), None)
                label = "" if raw_href_label is None else str(raw_href_label)
            normalized.append(
                {
                    "label": label,
                    "href": entry.get("href"),
                    "safe_href": sanitize_safe_url(entry.get("href")),
                    "on_click": entry.get("on_click"),
                    "index": index,
                    "total": total,
                }
            )
        else:
            normalized.append(
                {
                    "label": str(entry),
                    "href": None,
                    "safe_href": None,
                    "on_click": None,
                    "index": index,
                    "total": total,
                }
            )
    return normalized


def _has_modifier_key(event_obj: Any) -> bool:
    """Return whether a click event carries a navigation modifier key.

    Args:
        event_obj: DOM click event or mapping.

    Returns:
        ``True`` when meta, ctrl, shift, or alt is pressed.

    """
    if event_obj is None:
        return False
    for key in ("metaKey", "ctrlKey", "shiftKey", "altKey"):
        pressed = event_obj.get(key, False) if isinstance(event_obj, Mapping) else getattr(event_obj, key, False)
        if bool(pressed):
            return True
    return False


@define_component(custom_element_name="headless-breadcrumb")
def Breadcrumb(context: ComponentContext[BreadcrumbProps]) -> Any:
    """Render a semantic navigation trail.

    The trail renders as a ``nav`` landmark containing an ordered
    list. Non-final items with a safe href render as links, unsafe
    hrefs render as plain text without an ``href``, and the final
    item carries ``aria-current="page"``. When ``on_navigate`` is
    provided for a non-final link and no navigation modifier key is
    pressed, the click prevents default browser navigation before
    invoking ``on_navigate``. Decorative separators render only
    between items. Legacy ``class_name``/``class_*`` props raise
    ``TypeError``.

    Args:
        context: Component context carrying the breadcrumb props plus
            the ``cls``, ``cls_list``, ``cls_item``, ``cls_link``,
            ``cls_current``, and ``cls_separator`` props.

    Returns:
        The rendered headless breadcrumb element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    on_navigate = props.get("on_navigate")
    separator_raw = props.get("separator", "/")
    aria_label = props.get("aria_label")

    def _separator_text() -> str:
        """Return the current separator text.

        Returns:
            The separator string, defaulting to ``"/"``.

        """
        text = _unwrap(separator_raw, "/")
        return "/" if text is None else str(text)

    def _label_value() -> str:
        """Return the current nav aria-label value.

        Returns:
            The label string, defaulting to ``"Breadcrumb"``.

        """
        text = _unwrap(aria_label, None)
        return "Breadcrumb" if text is None else str(text)

    def _make_click(item: dict[str, Any], *, is_final: bool) -> Callable[[Any], None]:
        """Build a click handler for one breadcrumb item.

        Args:
            item: Normalized item mapping.
            is_final: Whether the item is the final trail entry.

        Returns:
            The click handler.

        """
        item_on_click = item.get("on_click")
        safe_href = item.get("safe_href")

        def _handler(_event_obj: Any = None) -> None:
            """Invoke the item and navigation callbacks.

            Args:
                _event_obj: DOM click event.

            """
            if callable(item_on_click):
                item_on_click()
            if (
                not is_final
                and callable(on_navigate)
                and isinstance(safe_href, str)
                and not _has_modifier_key(_event_obj)
            ):
                prevent = getattr(_event_obj, "preventDefault", None)
                if callable(prevent):
                    with contextlib.suppress(Exception):
                        prevent()
                on_navigate(safe_href)

        return _handler

    def _make_item(item: dict[str, Any]) -> Any:
        """Build one list item for a normalized breadcrumb entry.

        Args:
            item: Normalized item mapping.

        Returns:
            The rendered list item element.

        """
        index = int(item.get("index", 0))
        total = int(item.get("total", 0))
        is_final = total > 0 and index == total - 1
        label = str(item.get("label") or "")
        safe_href = item.get("safe_href")

        children: list[Any] = []
        if is_final:
            current_attrs: dict[str, Any] = {
                "aria-current": "page",
                "class": cls_attr(_CURRENT_CLASS, props.get("cls_current", None)),
            }
            if callable(item.get("on_click")):
                current_attrs[event("click")] = _make_click(item, is_final=True)
            children.append(create_element("span", current_attrs, label))
        elif isinstance(safe_href, str) and safe_href:
            link_attrs: dict[str, Any] = {
                "href": safe_href,
                "class": cls_attr(_LINK_CLASS, props.get("cls_link", None)),
                event("click"): _make_click(item, is_final=False),
            }
            children.append(create_element("a", link_attrs, label))
        else:
            span_attrs: dict[str, Any] = {}
            if callable(item.get("on_click")):
                span_attrs[event("click")] = _make_click(item, is_final=False)
            children.append(create_element("span", span_attrs, label))

        if not is_final:
            children.append(
                create_element(
                    "span",
                    {
                        "aria-hidden": "true",
                        "class": cls_attr(_SEPARATOR_CLASS, props.get("cls_separator", None)),
                    },
                    use_computed(_separator_text),
                )
            )
        return create_element(
            "li",
            {"class": cls_attr(_ITEM_CLASS, props.get("cls_item", None))},
            *children,
        )

    items_computed = use_computed(lambda: _normalize_items(props.get("items")))
    nav_attrs: dict[str, Any] = {
        "aria-label": use_computed(_label_value),
        "class": cls_attr(_ROOT_CLASS, props.get("cls", None)),
    }
    list_el = create_element(
        "ol",
        {"class": cls_attr(_LIST_CLASS, props.get("cls_list", None))},
        repeat(items_computed, _make_item),
    )
    return create_element("nav", nav_attrs, list_el)
