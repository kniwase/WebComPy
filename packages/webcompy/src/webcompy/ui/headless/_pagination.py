"""Headless Pagination component rendering bounded page controls."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue, repeat
from webcompy.elements.raw import create_element, event
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Pagination", "PaginationProps"]


class PaginationProps(TypedDict, total=False):
    """Props accepted by the headless ``Pagination`` component."""

    page: int | SignalBase[Any]
    total_pages: int | SignalBase[Any]
    on_page_change: Callable[[int], None]
    sibling_count: int | SignalBase[Any]
    cls: ClassValue
    cls_list: ClassValue
    cls_item: ClassValue
    cls_button: ClassValue
    cls_prev: ClassValue
    cls_next: ClassValue
    cls_ellipsis: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-pagination"
_LIST_CLASS = "webcompy-headless-pagination-list"
_ITEM_CLASS = "webcompy-headless-pagination-item"
_BUTTON_CLASS = "webcompy-headless-pagination-button"
_PREV_CLASS = "webcompy-headless-pagination-prev"
_NEXT_CLASS = "webcompy-headless-pagination-next"
_ELLIPSIS_CLASS = "webcompy-headless-pagination-ellipsis"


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


def _to_int(raw: Any, default: int) -> int:
    """Convert ``raw`` to an integer page number.

    Args:
        raw: Plain value or ``SignalBase`` holding the number.
        default: Fallback used when conversion fails.

    Returns:
        The integer value, or ``default`` when not convertible.

    """
    value = _unwrap(raw, None)
    if isinstance(value, bool):
        return int(value)
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        try:
            return int(float(value))  # type: ignore[arg-type]
        except (TypeError, ValueError, OverflowError):
            return default


def _clamp_page(page: int, total_pages: int) -> int:
    """Clamp ``page`` into ``[1, max(1, total_pages)]``.

    Args:
        page: Requested page number.
        total_pages: Total page count, possibly ``0`` or negative.

    Returns:
        The clamped page number.

    """
    return max(1, min(max(1, total_pages), page))


def _page_items(current: int, total_pages: int, sibling_count: int) -> list[tuple[str, Any]]:
    """Build the collapsed page-item sequence for the page list.

    Args:
        current: Clamped current page number.
        total_pages: Total page count.
        sibling_count: Neighbours shown on each side of the current page.

    Returns:
        Sequence of ``("page", number)`` and ``("ellipsis", index)`` items,
        always containing the first and last pages plus the sibling window.

    """
    total = max(1, total_pages)
    if total <= 1:
        return [("page", 1)]
    siblings = max(0, sibling_count)
    visible: set[int] = {1, total}
    window_size = 2 * siblings + 3
    if total <= window_size + 2:
        visible.update(range(1, total + 1))
    else:
        window_start = max(1, min(total - window_size + 1, current - siblings - 1))
        visible.update(range(window_start, window_start + window_size))
    ordered = sorted(visible)
    items: list[tuple[str, Any]] = []
    ellipsis_index = 0
    previous: int | None = None
    for number in ordered:
        if previous is not None and number - previous > 1:
            if number - previous == 2:
                items.append(("page", previous + 1))
            else:
                items.append(("ellipsis", ellipsis_index))
                ellipsis_index += 1
        items.append(("page", number))
        previous = number
    return items


@define_component(custom_element_name="headless-pagination")
def Pagination(context: ComponentContext[PaginationProps]) -> Any:
    """Render bounded pagination controls with an ``aria-current`` page.

    The ``page`` prop may be a plain integer (uncontrolled: an internal
    state seeded from it drives the active page), a ``SignalBase`` (written
    through on navigation when writable), or omitted (uncontrolled starting
    at page 1). ``total_pages`` accepts the same shapes; values of ``0`` or
    ``1`` disable both navigation buttons. The displayed page is clamped to
    ``[1, max(1, total_pages)]``, Previous is disabled on the first page and
    Next on the last page, and distant ranges collapse behind ellipsis
    indicators honouring ``sibling_count`` (default ``1``). Every effective
    navigation updates the active page and invokes ``on_page_change`` with
    the new page.

    Args:
        context: Component context carrying the pagination props plus the
            ``cls``, ``cls_list``, ``cls_item``, ``cls_button``, ``cls_prev``,
            ``cls_next``, and ``cls_ellipsis`` props.

    Returns:
        The rendered headless pagination element.

    Raises:
        TypeError: When a legacy ``class_name``/``class_*`` prop is given.

    """
    props = context.props or {}
    reject_legacy_class_props(props)

    page_raw = props.get("page")
    total_raw = props.get("total_pages", 1)
    sibling_raw = props.get("sibling_count", 1)
    on_page_change = props.get("on_page_change")

    external_signal: Any = page_raw if isinstance(page_raw, SignalBase) else None
    internal: Any = None
    if external_signal is None:
        initial_page = _to_int(page_raw, 1)
        internal = use_state("pagination-page", lambda value=initial_page: value)

    def _total_pages() -> int:
        """Return the raw total page count."""
        return _to_int(total_raw, 1)

    def _current_page() -> int:
        """Return the clamped effective current page."""
        if external_signal is not None:
            raw_page = _to_int(external_signal, 1)
        elif internal is not None:
            raw_page = _to_int(internal.value, 1)
        else:
            raw_page = 1
        return _clamp_page(raw_page, _total_pages())

    def _sibling_count() -> int:
        """Return the effective sibling count."""
        return max(0, _to_int(sibling_raw, 1))

    def _prev_disabled() -> bool:
        """Return whether the Previous button is disabled."""
        return _total_pages() <= 1 or _current_page() <= 1

    def _next_disabled() -> bool:
        """Return whether the Next button is disabled."""
        return _total_pages() <= 1 or _current_page() >= max(1, _total_pages())

    def _go_to(new_page: int) -> None:
        """Navigate to ``new_page`` clamped to range and notify."""
        clamped = _clamp_page(new_page, _total_pages())
        if clamped == _current_page():
            return
        if external_signal is not None:
            with contextlib.suppress(Exception):
                external_signal.value = clamped
        elif internal is not None:
            internal.value = clamped
        if callable(on_page_change):
            on_page_change(clamped)

    def _page_item_key(item: tuple[str, Any]) -> str:
        """Return the stable repeat key for one page item."""
        return f"{item[0]}-{item[1]}"

    def _make_page_item(item: tuple[str, Any], _key: str) -> Any:
        """Build one list item for a page or ellipsis entry."""
        kind, value = item
        if kind == "ellipsis":
            ellipsis = create_element(
                "span",
                {
                    "aria-hidden": "true",
                    "class": cls_attr(_ELLIPSIS_CLASS, props.get("cls_ellipsis", None)),
                },
                "…",
            )
            return create_element(
                "li",
                {"class": cls_attr(_ITEM_CLASS, props.get("cls_item", None))},
                ellipsis,
            )
        number = int(value)

        def _aria_current(page_number: int = number) -> Any:
            """Return ``"page"`` for the active page, else omit."""
            return "page" if _current_page() == page_number else False

        button_attrs: dict[str, Any] = {
            "type": "button",
            "aria-label": f"Page {number}",
            "aria-current": use_computed(_aria_current),
            "class": cls_attr(_BUTTON_CLASS, props.get("cls_button", None)),
            event("click"): lambda _ev, page_number=number: _go_to(page_number),
        }
        button = create_element("button", button_attrs, str(number))
        return create_element(
            "li",
            {"class": cls_attr(_ITEM_CLASS, props.get("cls_item", None))},
            button,
        )

    pages = use_computed(lambda: _page_items(_current_page(), _total_pages(), _sibling_count()))

    prev_attrs: dict[str, Any] = {
        "type": "button",
        "aria-label": "Previous",
        "disabled": use_computed(lambda: bool(_prev_disabled())),
        "aria-disabled": use_computed(lambda: "true" if _prev_disabled() else "false"),
        "class": cls_attr(
            f"{_BUTTON_CLASS} {_PREV_CLASS}",
            props.get("cls_button", None),
            props.get("cls_prev", None),
        ),
        event("click"): lambda _ev: _go_to(_current_page() - 1),
    }
    prev_button = create_element("button", prev_attrs, "Previous")
    prev_item = create_element(
        "li",
        {"class": cls_attr(_ITEM_CLASS, props.get("cls_item", None))},
        prev_button,
    )

    next_attrs: dict[str, Any] = {
        "type": "button",
        "aria-label": "Next",
        "disabled": use_computed(lambda: bool(_next_disabled())),
        "aria-disabled": use_computed(lambda: "true" if _next_disabled() else "false"),
        "class": cls_attr(
            f"{_BUTTON_CLASS} {_NEXT_CLASS}",
            props.get("cls_button", None),
            props.get("cls_next", None),
        ),
        event("click"): lambda _ev: _go_to(_current_page() + 1),
    }
    next_button = create_element("button", next_attrs, "Next")
    next_item = create_element(
        "li",
        {"class": cls_attr(_ITEM_CLASS, props.get("cls_item", None))},
        next_button,
    )

    page_list = create_element(
        "ul",
        {"class": cls_attr(_LIST_CLASS, props.get("cls_list", None))},
        prev_item,
        repeat(pages, _make_page_item, _page_item_key),
        next_item,
    )
    return create_element(
        "nav",
        {"aria-label": "Pagination", "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        page_list,
    )
