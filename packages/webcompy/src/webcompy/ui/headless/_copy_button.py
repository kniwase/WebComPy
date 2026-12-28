"""Headless CopyButton component copying text via the clipboard port."""

from __future__ import annotations

import contextlib
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element, event
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, CLIPBOARD_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["CopyButton", "CopyButtonProps"]


class CopyButtonProps(TypedDict, total=False):
    """Props accepted by the headless ``CopyButton`` component."""

    text: str | SignalBase[str]
    disabled: bool | SignalBase[bool]
    reset_key: Any
    cls: ClassValue
    cls_status: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-copy-button"
_STATUS_CLASS = "webcompy-headless-copy-button-status"


def _read_text(raw: Any) -> str:
    value = raw.value if isinstance(raw, SignalBase) else raw
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


def _read_bool(raw: Any) -> bool:
    if isinstance(raw, SignalBase):
        return bool(raw.value)
    return bool(raw)


@define_component(custom_element_name="headless-copy-button")
def CopyButton(context: ComponentContext[CopyButtonProps]) -> Any:
    """Render a button that copies text via the clipboard port.

    Click activation writes the current ``text`` value through the
    DI-provided clipboard port scheduled on the async scheduler port,
    exposing ``data-state="idle"``, ``"copied"``, or ``"error"`` on the
    root element with an accessible status announcement for the outcome.
    Changing a ``SignalBase`` ``text`` or ``reset_key`` returns the
    state to ``"idle"`` (plain values are captured at setup and do not
    trigger a reset), a failure to resolve the clipboard or scheduler
    port sets ``"error"`` with a ``"Copy failed"`` announcement, and a
    no-op clipboard port keeps the state at ``"idle"`` without error.
    The ``default`` slot supplies the button label.

    Args:
        context: Component context carrying the copy props plus the
            ``cls`` and ``cls_status`` props and the ``default`` slot.

    Returns:
        The rendered headless copy button element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    text_raw = props.get("text", "")
    disabled_raw = props.get("disabled", False)
    reset_raw = props.get("reset_key")

    state = use_state("copy-button-state", lambda: "idle")
    status_message = use_state("copy-button-status", lambda: "")
    generation = [0]

    def _reset_to_idle(_value: Any = None) -> None:
        generation[0] += 1
        state.value = "idle"
        status_message.value = ""

    consumers: list[Any] = []
    if isinstance(text_raw, SignalBase):
        consumers.append(text_raw.on_after_updating(lambda _v: _reset_to_idle()))
    if isinstance(reset_raw, SignalBase):
        consumers.append(reset_raw.on_after_updating(lambda _v: _reset_to_idle()))
    if consumers:

        def _on_destroy() -> None:
            for consumer in consumers:
                with contextlib.suppress(Exception):
                    consumer_destroy(consumer)

        _register_before_destroy_chained(_on_destroy)

    def _handle_click(_event_obj: Any = None) -> None:
        if _read_bool(disabled_raw):
            return
        try:
            port = inject(CLIPBOARD_PORT_KEY, default=None)
        except Exception:
            state.value = "error"
            status_message.value = "Copy failed"
            return
        if port is None or getattr(port, "noop", False):
            return
        text_value = _read_text(text_raw)
        click_generation = generation[0]

        async def _write() -> None:
            try:
                await port.write_text(text_value)
            except Exception:
                if generation[0] == click_generation:
                    state.value = "error"
                    status_message.value = "Copy failed"
            else:
                if generation[0] == click_generation:
                    state.value = "copied"
                    status_message.value = "Copied"

        coro = _write()
        try:
            scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
        except Exception:
            with contextlib.suppress(Exception):
                coro.close()
            if generation[0] == click_generation:
                state.value = "error"
                status_message.value = "Copy failed"
            return
        if scheduler is not None:
            try:
                scheduler.schedule(coro)
            except Exception:
                with contextlib.suppress(Exception):
                    coro.close()
                if generation[0] == click_generation:
                    state.value = "error"
                    status_message.value = "Copy failed"
            return
        try:
            from webcompy.aio._aio import aio_run

            aio_run(coro)
        except Exception:
            with contextlib.suppress(Exception):
                coro.close()
            if generation[0] == click_generation:
                state.value = "error"
                status_message.value = "Copy failed"

    button_attrs: dict[str, Any] = {
        "type": "button",
        event("click"): _handle_click,
    }
    if isinstance(disabled_raw, SignalBase):
        button_attrs["disabled"] = use_computed(lambda: bool(_read_bool(disabled_raw)))
    elif _read_bool(disabled_raw):
        button_attrs["disabled"] = True

    button_children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, (list, tuple)):
            button_children.extend(content)
        else:
            button_children.append(content)
    button = create_element("button", button_attrs, *button_children)

    status = create_element(
        "span",
        {
            "role": "status",
            "aria-live": "polite",
            "class": cls_attr(_STATUS_CLASS, props.get("cls_status", None)),
        },
        use_computed(lambda: status_message.value),
    )

    root_attrs: dict[str, Any] = {
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
        "data-state": use_computed(lambda: state.value),
    }
    return create_element("span", root_attrs, button, status)
