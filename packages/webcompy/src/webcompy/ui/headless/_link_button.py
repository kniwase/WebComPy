"""Headless LinkButton component rendering a styled anchor."""

from __future__ import annotations

import contextlib
from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.signal import Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._url_utils import validate_url

__all__ = ["LinkButton", "LinkButtonProps"]


class LinkButtonProps(TypedDict, total=False):
    """Props accepted by the headless ``LinkButton`` component."""

    href: str | SignalBase[str | None] | None
    external: bool
    target: str | SignalBase[str | None] | None
    rel: str | SignalBase[str | None] | None
    disabled: bool | SignalBase[bool]
    aria_label: str
    id: str
    cls: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-link-button"
_ALLOWED_SCHEMES = frozenset({"http", "https", "mailto"})


@define_component(custom_element_name="headless-link-button")
def LinkButton(context: ComponentContext[LinkButtonProps]) -> Any:
    """Render a headless link button anchor.

    The anchor displays its ``default`` slot. The ``href`` URL must
    pass the shared allowlist validation with the ``http``, ``https``,
    and ``mailto`` schemes; an omitted, ``None``, non-string, or
    unsafe initial ``href`` raises synchronously, including while
    ``disabled`` is true. A later unsafe reactive ``href`` update
    omits the ``href`` attribute before the error is reported. When
    ``external`` is true, ``target`` becomes ``"_blank"`` and the
    ``noopener`` and ``noreferrer`` tokens are merged into ``rel``;
    the same merge applies when the effective target is ``"_blank"``.
    While ``disabled`` is true, ``href``, ``target``, and ``rel`` are
    omitted and the anchor carries ``role="link"`` with
    ``aria-disabled="true"``.

    Args:
        context: Component context carrying the link props plus the
            ``cls`` prop and the ``default`` slot.

    Returns:
        The rendered headless link button element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)

    href_raw: Any = props.get("href") if "href" in props else None
    href_signal: Any = href_raw if isinstance(href_raw, SignalBase) else None
    initial_raw: Any = href_signal.value if href_signal is not None else href_raw
    validated_initial = validate_url(initial_raw, allowed_schemes=_ALLOWED_SCHEMES)
    href_attr: Signal[str | Literal[False]] = Signal(validated_initial)

    external_raw: Any = props.get("external", False)
    target_raw: Any = props.get("target")
    rel_raw: Any = props.get("rel")
    disabled_raw: Any = props.get("disabled", False)

    consumers: list[Any] = []
    destroyed_box: list[bool] = [False]

    def _on_href_update(_value: Any = None) -> None:
        if destroyed_box[0] or href_signal is None:
            return
        raw = href_signal.value
        try:
            validated = validate_url(raw, allowed_schemes=_ALLOWED_SCHEMES)
        except ValueError:
            href_attr.value = False
            raise
        href_attr.value = validated

    def _destroy_consumers() -> None:
        destroyed_box[0] = True
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)
        consumers.clear()

    _register_before_destroy_chained(_destroy_consumers)
    if href_signal is not None:
        consumers.append(href_signal.on_after_updating(_on_href_update))

    def _read_bool(raw: Any) -> bool:
        if isinstance(raw, SignalBase):
            return bool(raw.value)
        return bool(raw)

    def _read_text(raw: Any) -> str:
        value = raw.value if isinstance(raw, SignalBase) else raw
        return value if isinstance(value, str) else ""

    def _is_disabled() -> bool:
        return _read_bool(disabled_raw)

    def _is_external() -> bool:
        return _read_bool(external_raw)

    def _href_value() -> str | Literal[False]:
        if _is_disabled():
            return False
        return href_attr.value

    def _role_value() -> str | Literal[False]:
        if _is_disabled() or href_attr.value is False:
            return "link"
        return False

    def _aria_disabled_value() -> str | Literal[False]:
        return "true" if _is_disabled() else False

    def _target_value() -> str | Literal[False]:
        if _is_disabled():
            return False
        if _is_external():
            return "_blank"
        target_text = _read_text(target_raw)
        return target_text if target_text else False

    def _rel_value() -> str | Literal[False]:
        if _is_disabled():
            return False
        rel_text = _read_text(rel_raw)
        target_text = _read_text(target_raw)
        needs_merge = _is_external() or target_text.lower() == "_blank"
        if not needs_merge:
            return rel_text if rel_text else False
        tokens: list[str] = []
        seen: set[str] = set()
        for token in rel_text.split():
            lowered = token.lower()
            if lowered in ("noopener", "noreferrer"):
                if lowered in seen:
                    continue
                seen.add(lowered)
                tokens.append(lowered)
            else:
                tokens.append(token)
        for required_token in ("noopener", "noreferrer"):
            if required_token not in seen:
                tokens.append(required_token)
        return " ".join(tokens)

    attrs: dict[str, Any] = {
        "href": use_computed(_href_value),
        "target": use_computed(_target_value),
        "rel": use_computed(_rel_value),
        "role": use_computed(_role_value),
        "aria-disabled": use_computed(_aria_disabled_value),
        "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
    }
    if props.get("id"):
        attrs["id"] = props["id"]
    if props.get("aria_label"):
        attrs["aria-label"] = props["aria_label"]

    children: list[Any] = []
    content = context.slots("default", fallback=lambda: None)
    if content is not None:
        if isinstance(content, (list, tuple)):
            children.extend(content)
        else:
            children.append(content)
    return create_element("a", attrs, *children)
