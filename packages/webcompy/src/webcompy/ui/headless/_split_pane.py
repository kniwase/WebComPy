"""Headless SplitPane component rendering a resizable two-pane container."""

from __future__ import annotations

import contextlib
import math
from collections.abc import Callable
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element, event
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["SplitPane", "SplitPaneProps"]


class SplitPaneProps(TypedDict, total=False):
    """Props accepted by the headless ``SplitPane`` component."""

    orientation: str
    ratio: float | SignalBase[Any]
    min_ratio: float
    max_ratio: float
    step: float
    on_change: Callable[[float], None]
    cls: ClassValue
    cls_first: ClassValue
    cls_second: ClassValue
    cls_handle: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-split-pane"
_FIRST_CLASS = "webcompy-headless-split-pane-first"
_SECOND_CLASS = "webcompy-headless-split-pane-second"
_HANDLE_CLASS = "webcompy-headless-split-pane-handle"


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


def _to_float(raw: Any, default: float, name: str) -> float:
    """Convert ``raw`` to a finite float.

    Args:
        raw: Plain value or ``SignalBase`` to convert.
        default: Value used when ``raw`` is ``None``.
        name: Error-message fragment naming the prop (``"ratio"`` or ``"step"``).

    Returns:
        The converted finite float.

    Raises:
        ValueError: When the value is not a finite number.

    """
    value = _unwrap(raw, default)
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    return result


def _clamp(value: float, minimum: float, maximum: float) -> float:
    """Clamp ``value`` into the inclusive range ``[minimum, maximum]``.

    Args:
        value: Ratio to clamp.
        minimum: Lower bound.
        maximum: Upper bound.

    Returns:
        The clamped ratio.

    """
    return max(minimum, min(maximum, value))


def _fmt_percent(value: float) -> str:
    """Format a percent-scale number without a trailing ``.0``.

    Args:
        value: Percent-scale number (``0`` to ``100``).

    Returns:
        The formatted number string.

    """
    rounded = round(float(value), 10)
    if rounded == int(rounded):
        return str(int(rounded))
    return repr(rounded)


def _event_field(event_obj: Any, name: str) -> Any:
    """Read a field from a dispatched event object or mapping.

    Args:
        event_obj: Event object, mapping, or ``None``.
        name: Field name such as ``"key"`` or ``"clientX"``.

    Returns:
        The field value, or ``None`` when absent.

    """
    if isinstance(event_obj, dict):
        return event_obj.get(name)
    return getattr(event_obj, name, None)


def _event_coord(event_obj: Any) -> tuple[float, float]:
    """Extract the ``(clientX, clientY)`` coordinate pair from an event.

    Args:
        event_obj: Pointer or mouse event object.

    Returns:
        The coordinate pair, defaulting missing components to ``0.0``.

    """

    def _part(name: str) -> float:
        raw = _event_field(event_obj, name)
        try:
            return float(raw) if raw is not None else 0.0
        except (TypeError, ValueError):
            return 0.0

    return (_part("clientX"), _part("clientY"))


def _already_handled(event_obj: Any) -> bool:
    """Mark an event as processed by SplitPane drag handling.

    Args:
        event_obj: Event object shared between handle and document listeners.

    Returns:
        ``True`` when the event was already marked, ``False`` otherwise.

    """
    try:
        if getattr(event_obj, "_webcompy_split_pane_handled", False):
            return True
        event_obj._webcompy_split_pane_handled = True
    except Exception:
        return False
    return False


def _rect_tuple(node: Any) -> tuple[float, float, float, float] | None:
    """Read ``(left, top, width, height)`` for a DOM node.

    Args:
        node: DOM node whose bounding rectangle is read.

    Returns:
        The rectangle tuple, or ``None`` when no size can be determined.

    """
    if node is None:
        return None

    def _float_from(source: Any, name: str, fallback: float = 0.0) -> float:
        try:
            raw = source.get(name) if isinstance(source, dict) else getattr(source, name, None)
            return float(raw) if raw is not None else fallback
        except (TypeError, ValueError):
            return fallback

    rect: Any = None
    getter = getattr(node, "getBoundingClientRect", None)
    if callable(getter):
        with contextlib.suppress(Exception):
            rect = getter()
    if rect is not None:
        width = _float_from(rect, "width")
        height = _float_from(rect, "height")
        if width <= 0:
            width = _float_from(node, "clientWidth")
        if height <= 0:
            height = _float_from(node, "clientHeight")
        if width > 0 or height > 0:
            return (_float_from(rect, "left"), _float_from(rect, "top"), width, height)
        return None
    width = _float_from(node, "clientWidth")
    height = _float_from(node, "clientHeight")
    if width > 0 or height > 0:
        return (0.0, 0.0, width, height)
    return None


def _container_rect(event_obj: Any) -> tuple[float, float, float, float] | None:
    """Resolve the pane container rectangle for a drag event.

    Args:
        event_obj: Pointer or mouse event carrying a ``target`` handle node.

    Returns:
        The container rectangle (the handle's parent), falling back to the
        handle rectangle, or ``None`` when unavailable.

    """
    target = _event_field(event_obj, "target")
    parent = getattr(target, "parentNode", None) if target is not None else None
    for node in (parent, target):
        rect = _rect_tuple(node)
        if rect is not None:
            return rect
    return None


def _prevent_default(event_obj: Any) -> None:
    """Call ``preventDefault`` on an event when available.

    Args:
        event_obj: Event object to cancel.

    """
    fn = getattr(event_obj, "preventDefault", None)
    if callable(fn):
        with contextlib.suppress(Exception):
            fn()


@define_component(custom_element_name="headless-split-pane")
def SplitPane(context: ComponentContext[SplitPaneProps]) -> Any:
    """Render a keyboard- and pointer-resizable two-pane container.

    The two panes named by the ``first`` and ``second`` slots are
    separated by a ``role="separator"`` handle whose split ratio is
    clamped to ``[min_ratio, max_ratio]``. The handle exposes the
    percent-scale (``0`` to ``100``) ``aria-valuemin``, ``aria-valuemax``,
    and ``aria-valuenow`` attributes; ``aria-orientation`` is
    ``"vertical"`` for a horizontal split and ``"horizontal"`` for a
    vertical split, while the root carries ``data-orientation`` with the
    configured orientation. Arrow keys adjust the ratio by ``step``
    (``ArrowRight``/``ArrowLeft`` horizontally, ``ArrowDown``/``ArrowUp``
    vertically) and ``Home``/``End`` jump to the bounds; pointer or mouse
    drags on the handle adjust the ratio live through document-level
    move/up listeners that are removed on release and on destroy.
    Every adjustment is reported through ``on_change``. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the split pane props plus
            the ``cls``, ``cls_first``, ``cls_second``, and
            ``cls_handle`` props and the ``first`` and ``second`` slots.

    Returns:
        The rendered headless split pane element.

    Raises:
        ValueError: When ``orientation`` is not ``"horizontal"`` or
            ``"vertical"``, a numeric prop is not finite, the ratio
            bounds do not satisfy ``0 <= min_ratio < max_ratio <= 1``, or
            ``step`` is not positive.

    """
    props = context.props or {}
    reject_legacy_class_props(props)

    orientation = str(_unwrap(props.get("orientation"), "horizontal"))
    if orientation not in ("horizontal", "vertical"):
        raise ValueError("orientation must be 'horizontal' or 'vertical'")
    horizontal = orientation == "horizontal"

    min_ratio = _to_float(props.get("min_ratio"), 0.1, "ratio")
    max_ratio = _to_float(props.get("max_ratio"), 0.9, "ratio")
    step = _to_float(props.get("step"), 0.05, "step")
    if min_ratio < 0 or max_ratio > 1 or min_ratio >= max_ratio:
        raise ValueError("ratio bounds must satisfy 0 <= min_ratio < max_ratio <= 1")
    if step <= 0:
        raise ValueError("step must be greater than zero")

    initial_ratio = _to_float(props.get("ratio"), 0.5, "ratio")
    on_change = props.get("on_change")
    ratio_raw = props.get("ratio")
    ratio_signal: Any = ratio_raw if isinstance(ratio_raw, SignalBase) else None

    state = use_state(lambda: _clamp(initial_ratio, min_ratio, max_ratio))

    def _current_ratio() -> float:
        """Return the effective split ratio clamped to the bounds."""
        if ratio_signal is not None:
            try:
                value = float(ratio_signal.value)
            except Exception:
                value = float(state.value)
            else:
                if math.isfinite(value):
                    return _clamp(value, min_ratio, max_ratio)
        return _clamp(float(state.value), min_ratio, max_ratio)

    def _apply_ratio(new_value: float) -> None:
        """Store ``new_value`` clamped and notify ``on_change``."""
        clamped = _clamp(float(new_value), min_ratio, max_ratio)
        if clamped == _current_ratio():
            return
        state.value = clamped
        if ratio_signal is not None:
            with contextlib.suppress(Exception):
                ratio_signal.value = clamped
        if callable(on_change):
            on_change(clamped)

    def _sync_from_signal(_value: Any = None) -> None:
        """Mirror an external ratio signal change into internal state."""
        try:
            value = float(ratio_signal.value)
        except Exception:
            return
        if math.isfinite(value):
            state.value = _clamp(value, min_ratio, max_ratio)

    consumers: list[Any] = []
    if ratio_signal is not None:
        with contextlib.suppress(Exception):
            consumers.append(ratio_signal.on_after_updating(lambda _v: _sync_from_signal()))

    dragging = [False]
    drag_start = [(0.0, 0.0)]
    drag_start_ratio = [0.5]
    drag_rect: list[tuple[float, float, float, float] | None] = [None]
    last_coord: list[tuple[float, float] | None] = [None]
    doc_cleanups: list[Callable[[], None]] = []

    def _cleanup_drag_listeners() -> None:
        """Remove every registered document drag listener."""
        while doc_cleanups:
            fn = doc_cleanups.pop()
            with contextlib.suppress(Exception):
                fn()

    def _on_destroy() -> None:
        """End any active drag and drop signal subscriptions."""
        dragging[0] = False
        drag_rect[0] = None
        _cleanup_drag_listeners()
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)

    def _on_keydown(event_obj: Any = None) -> None:
        """Adjust the ratio from separator keyboard interaction."""
        key = _event_field(event_obj, "key")
        if not isinstance(key, str):
            return
        current = _current_ratio()
        new_value: float | None = None
        if key == "Home":
            new_value = min_ratio
        elif key == "End":
            new_value = max_ratio
        elif horizontal and key == "ArrowRight":
            new_value = current + step
        elif horizontal and key == "ArrowLeft":
            new_value = current - step
        elif not horizontal and key == "ArrowDown":
            new_value = current + step
        elif not horizontal and key == "ArrowUp":
            new_value = current - step
        if new_value is None:
            return
        _apply_ratio(new_value)
        _prevent_default(event_obj)

    def _on_down(event_obj: Any = None) -> None:
        """Begin a pointer or mouse drag and listen at document level."""
        if dragging[0]:
            return
        dragging[0] = True
        drag_start[0] = _event_coord(event_obj)
        drag_start_ratio[0] = _current_ratio()
        drag_rect[0] = _container_rect(event_obj)
        last_coord[0] = None
        try:
            dom = inject(DOM_PORT_KEY, default=None)
        except Exception:
            dom = None
        if dom is not None:
            for event_name, handler in (
                ("pointermove", _on_move),
                ("mousemove", _on_move),
                ("pointerup", _on_up),
                ("mouseup", _on_up),
            ):
                with contextlib.suppress(Exception):
                    doc_cleanups.append(dom.add_document_event_listener(event_name, handler))
        _prevent_default(event_obj)

    def _on_move(event_obj: Any = None) -> None:
        """Update the ratio from an active drag position."""
        if not dragging[0] or _already_handled(event_obj):
            return
        coord = _event_coord(event_obj)
        if last_coord[0] == coord:
            return
        last_coord[0] = coord
        rect = drag_rect[0]
        if rect is None:
            return
        start_x, start_y = drag_start[0]
        if horizontal:
            size = rect[2]
            if size <= 0:
                return
            new_value = drag_start_ratio[0] + (coord[0] - start_x) / size
        else:
            size = rect[3]
            if size <= 0:
                return
            new_value = drag_start_ratio[0] + (coord[1] - start_y) / size
        _apply_ratio(new_value)

    def _on_up(event_obj: Any = None) -> None:
        """End the drag and remove the document listeners."""
        if _already_handled(event_obj) or not dragging[0]:
            return
        dragging[0] = False
        drag_rect[0] = None
        last_coord[0] = None
        _cleanup_drag_listeners()

    _register_before_destroy_chained(_on_destroy)

    first_content = context.slots("first", fallback=lambda: None)
    second_content = context.slots("second", fallback=lambda: None)

    def _pane_children(content: Any) -> list[Any]:
        """Normalize slot content into a children list."""
        if content is None:
            return []
        if isinstance(content, (list, tuple)):
            return list(content)
        return [content]

    handle_attrs: dict[str, Any] = {
        "role": "separator",
        "tabindex": "0",
        "aria-orientation": "vertical" if horizontal else "horizontal",
        "aria-valuemin": _fmt_percent(min_ratio * 100),
        "aria-valuemax": _fmt_percent(max_ratio * 100),
        "aria-valuenow": use_computed(lambda: _fmt_percent(_current_ratio() * 100)),
        "class": cls_attr(_HANDLE_CLASS, props.get("cls_handle", None)),
        event("keydown"): _on_keydown,
        event("pointerdown"): _on_down,
        event("mousedown"): _on_down,
        event("pointermove"): _on_move,
        event("mousemove"): _on_move,
        event("pointerup"): _on_up,
        event("mouseup"): _on_up,
    }
    handle = create_element("div", handle_attrs)

    first_el = create_element(
        "div",
        {
            "class": cls_attr(_FIRST_CLASS, props.get("cls_first", None)),
            "style": use_computed(lambda: f"flex: 0 0 {_fmt_percent(_current_ratio() * 100)}%"),
        },
        *_pane_children(first_content),
    )
    second_el = create_element(
        "div",
        {"class": cls_attr(_SECOND_CLASS, props.get("cls_second", None))},
        *_pane_children(second_content),
    )

    root_attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "data-orientation": orientation,
    }
    return create_element("div", root_attrs, first_el, handle, second_el)
