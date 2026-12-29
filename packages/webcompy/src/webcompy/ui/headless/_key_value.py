"""Headless KeyValue component rendering structured pairs as a definition list."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements import ClassValue, repeat, switch
from webcompy.elements.raw import create_element, event
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, CLIPBOARD_PORT_KEY
from webcompy.signal import use_computed
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["KeyValue", "KeyValueProps"]


class KeyValueProps(TypedDict, total=False):
    """Props accepted by the headless ``KeyValue`` component."""

    items: Mapping[str, Any] | Sequence[tuple[str, Any]] | SignalBase[Any]
    copyable: bool | SignalBase[bool]
    layout: str | SignalBase[str]
    cls: ClassValue
    cls_item: ClassValue
    cls_key: ClassValue
    cls_value: ClassValue
    cls_copy: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-key-value"
_ITEM_CLASS = "webcompy-headless-key-value-item"
_KEY_CLASS = "webcompy-headless-key-value-key"
_VALUE_CLASS = "webcompy-headless-key-value-value"
_COPY_CLASS = "webcompy-headless-key-value-copy"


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


def _normalize_items(raw: Any) -> list[tuple[Any, Any]]:
    """Normalize mapping or pair-sequence items into ordered pairs.

    Args:
        raw: Mapping, sequence of ``(key, value)`` pairs, signal holding
            either, or ``None``.

    Returns:
        Ordered ``(key, value)`` pairs; malformed entries are skipped.

    """
    value = _unwrap(raw, None)
    if value is None or isinstance(value, (str, bytes)):
        return []
    if isinstance(value, Mapping):
        return list(value.items())
    pairs: list[tuple[Any, Any]] = []
    try:
        iterator = iter(value)
    except TypeError:
        return []
    for entry in iterator:
        if isinstance(entry, (str, bytes)):
            continue
        try:
            key, item_value = entry
        except (TypeError, ValueError):
            continue
        pairs.append((key, item_value))
    return pairs


def _stringify(value: Any) -> str:
    """Coerce a key or value to display text.

    Args:
        value: Value to stringify, possibly wrapped in a signal.

    Returns:
        The ``str()`` of the unwrapped value (``""`` for ``None``).

    """
    unwrapped = _unwrap(value, None)
    return "" if unwrapped is None else str(unwrapped)


def _schedule_copy(text: str) -> None:
    """Write ``text`` through the clipboard port on the async scheduler.

    All failures are contained: the write coroutine catches every
    exception so no unhandled task exception escapes, a missing or
    no-op clipboard port is a silent no-op, and the coroutine is
    closed when the scheduler port is missing or scheduling fails.

    Args:
        text: Stringified value to copy.

    """
    try:
        port = inject(CLIPBOARD_PORT_KEY, default=None)
    except Exception:
        return
    if port is None or getattr(port, "noop", False):
        return

    async def _write() -> None:
        """Write the text, swallowing every failure."""
        with contextlib.suppress(Exception):
            await port.write_text(text)

    coro = _write()
    try:
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    except Exception:
        with contextlib.suppress(Exception):
            coro.close()
        return
    if scheduler is None:
        with contextlib.suppress(Exception):
            coro.close()
        return
    try:
        scheduler.schedule(coro)
    except Exception:
        with contextlib.suppress(Exception):
            coro.close()


@define_component(custom_element_name="headless-key-value")
def KeyValue(context: ComponentContext[KeyValueProps]) -> Any:
    """Render key-value pairs inside a definition list.

    Items are supplied as an ordered mapping or a sequence of
    ``(key, value)`` pairs rendered as ``<dt>``/``<dd>`` elements in
    order, each pair wrapped in an item element carrying ``cls_item``.
    When ``copyable`` is set, each item gains a copy button writing the
    stringified value through the DI clipboard port scheduled on the
    async scheduler port; failures never surface as unhandled task
    exceptions. A signal ``copyable`` shows and hides the copy
    buttons reactively. When ``items`` is a signal, adding, removing, or
    updating entries re-renders the definition list reactively, and a
    signal ``layout`` updates ``data-layout`` reactively. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the key-value props plus
            the ``cls``, ``cls_item``, ``cls_key``, ``cls_value``, and
            ``cls_copy`` props.

    Returns:
        The rendered headless key-value element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)

    pairs_computed = use_computed(lambda: _normalize_items(props.get("items")))
    copyable_computed = use_computed(lambda: bool(_unwrap(props.get("copyable", False), False)))

    def _make_copy_handler(text: str) -> Callable[[Any], None]:
        """Build the click handler copying one fixed string.

        Args:
            text: Stringified item value captured for this handler.

        Returns:
            A click handler scheduling the clipboard write.

        """

        def _on_click(_event_obj: Any = None) -> None:
            """Schedule the clipboard write for the captured text."""
            _schedule_copy(text)

        return _on_click

    def _make_item(pair: tuple[Any, Any]) -> Any:
        """Build one item element wrapping a ``dt``/``dd`` pair."""
        key, value = pair
        key_text = _stringify(key)
        value_text = _stringify(value)
        item_children: list[Any] = [
            create_element(
                "dt",
                {"class": cls_attr(_KEY_CLASS, props.get("cls_key", None))},
                key_text,
            ),
            create_element(
                "dd",
                {"class": cls_attr(_VALUE_CLASS, props.get("cls_value", None))},
                value_text,
            ),
        ]

        def _make_copy_button() -> Any:
            """Build the copy button for this item."""
            copy_attrs: dict[str, Any] = {
                "type": "button",
                "aria-label": f"Copy {key_text}" if key_text else "Copy",
                "class": cls_attr(_COPY_CLASS, props.get("cls_copy", None)),
                event("click"): _make_copy_handler(value_text),
            }
            return create_element(
                "button",
                copy_attrs,
                create_element("span", {"aria-hidden": "true"}, "Copy"),
            )

        item_children.append(switch({"case": copyable_computed, "generator": _make_copy_button}))
        return create_element(
            "div",
            {"class": cls_attr(_ITEM_CLASS, props.get("cls_item", None))},
            *item_children,
        )

    dl_attrs: dict[str, Any] = {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))}
    layout_raw = props.get("layout")
    if isinstance(layout_raw, SignalBase):

        def _layout_value() -> Any:
            """Return the current layout attribute value, or ``False`` to omit it."""
            layout_value = _unwrap(layout_raw, None)
            return str(layout_value) if layout_value is not None else False

        dl_attrs["data-layout"] = use_computed(_layout_value)
    else:
        layout = _unwrap(layout_raw, None)
        if layout is not None:
            dl_attrs["data-layout"] = str(layout)
    return create_element("dl", dl_attrs, repeat(pairs_computed, _make_item))
