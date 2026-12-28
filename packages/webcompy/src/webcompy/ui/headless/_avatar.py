"""Headless Avatar component rendering an image or initials fallback."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue, switch
from webcompy.elements.raw import create_element, event
from webcompy.signal import use_computed, use_state
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["Avatar", "AvatarProps"]


class AvatarProps(TypedDict, total=False):
    """Props accepted by the headless ``Avatar`` component."""

    src: str
    name: str
    alt: str
    size: Literal["sm", "md", "lg"]
    cls: ClassValue
    cls_img: ClassValue
    cls_fallback: ClassValue


_SIZES = ("sm", "md", "lg")

_FRAMEWORK_CLASS = "webcompy-headless-avatar"
_IMG_CLASS = "webcompy-headless-avatar-img"
_FALLBACK_CLASS = "webcompy-headless-avatar-fallback"


@define_component(custom_element_name="headless-avatar")
def Avatar(context: ComponentContext[AvatarProps]) -> Any:
    """Render an avatar image or a deterministic initials fallback.

    When ``src`` is provided the avatar renders an image; an image
    ``error`` event flips internal state so the avatar falls back to
    initials derived from ``name``. The fallback trims and collapses
    whitespace in ``name``, uses the first characters of the first
    and last words for multi-word names, up to the first two
    characters for a single-word name, and ``?`` for an empty name,
    carrying the collapsed name as its ``aria-label``. The ``size``
    prop (``sm``, ``md``, or ``lg``; default ``md``) selects the
    avatar size; unknown values fall back to ``md``.

    Args:
        context: Component context carrying the ``src``, ``name``,
            ``alt``, and ``size`` props plus the ``cls``, ``cls_img``,
            and ``cls_fallback`` class pass-through props.

    Returns:
        The rendered headless avatar element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    src_value = props.get("src") or ""
    if not isinstance(src_value, str):
        src_value = str(src_value)
    name_value = props.get("name") or ""
    if not isinstance(name_value, str):
        name_value = str(name_value)
    alt_raw = props.get("alt")
    alt_text = alt_raw if isinstance(alt_raw, str) else " ".join(name_value.split())
    size_value = props.get("size", "md")
    if size_value not in _SIZES:
        size_value = "md"
    words = name_value.split()
    if not words:
        initials = "?"
    elif len(words) == 1:
        initials = words[0][:2].upper()
    else:
        initials = f"{words[0][0]}{words[-1][0]}".upper()
    fallback_label = " ".join(words) or "?"
    errored = use_state(lambda: False)
    show_fallback = use_computed(lambda: bool(errored.value) or not src_value)

    def _on_error(_ev: Any = None) -> None:
        errored.value = True

    def _make_img() -> Any:
        return create_element(
            "img",
            {
                "src": src_value,
                "alt": alt_text,
                "class": cls_attr(_IMG_CLASS, props.get("cls_img", None)),
                event("error"): _on_error,
            },
        )

    def _make_fallback() -> Any:
        return create_element(
            "span",
            {
                "aria-label": fallback_label,
                "class": cls_attr(_FALLBACK_CLASS, props.get("cls_fallback", None)),
            },
            initials,
        )

    content = switch(
        {"case": show_fallback, "generator": _make_fallback},
        default=_make_img,
    )
    root_attrs: dict[str, Any] = {
        "data-size": size_value,
        "class": cls_attr(f"{_FRAMEWORK_CLASS} {_FRAMEWORK_CLASS}--{size_value}", props.get("cls", None)),
    }
    return create_element("span", root_attrs, content)
